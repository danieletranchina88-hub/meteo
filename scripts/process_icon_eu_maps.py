#!/usr/bin/env python3
"""Esporta mappe ICON-EU/DWD senza dipendere dalla pipeline ICON-2I."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
from http.client import IncompleteRead, RemoteDisconnected
import json
from pathlib import Path
import re
import shutil
import struct
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import eccodes as ec
import numpy as np

from icon_eu_fronts import specific_humidity
from scipy.spatial import cKDTree
import thermodynamics as thermo

# Solo un modello regionale: ritaglia senza inventare estensione e decima a
# 0,125 gradi (circa 14 km N/S), non confondere col passo nativo 0,0625.
BOUNDS = (-20.0, 45.0, 31.0, 69.0)
GRID_STEP, CADENCE, MAX_HOURS = .125, 3, 120
# Il feed nativo è orario per i campi frontali fino a +78 h. Dopo
# passerebbe a 3 h: niente ore interpolate o cambio del metodo di tracking.
FRONT_MAX_HOURS = 78
LEGACY_MAP_MAX_HOURS = 72
BASE_URL = "https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p"
GRID_NEIGHBOUR_KM = 12.0
MAX_STEP_BYTES = 2_500_000
MAX_SNAPSHOT_BYTES = 95_000_000
FRONT_DATA_VERSION = 2
NODATA = -32768
SCALES = {
    "temp": (.05, 0), "rain": (.02, 0), "press": (.1, 1000),
    "rh": (1, 0), "cloud": (1, 0), "gust": (1, 0),
    "geopot500": (1, 5000), "wind_u": (.02, 0), "wind_v": (.02, 0),
}
SURFACE = {
    "temp": ("t_2m", "T_2M"), "dew": ("td_2m", "TD_2M"),
    "u": ("u_10m", "U_10M"), "v": ("v_10m", "V_10M"),
    "tp": ("tot_prec", "TOT_PREC"), "msl": ("pmsl", "PMSL"),
    "ps": ("ps", "PS"), "cloud": ("clct", "CLCT"),
}
OPTIONAL = {
    "gust": ("vmax_10m", "VMAX_10M"), "cape": ("cape_ml", "CAPE_ML"),
    "freezing": ("hzerocl", "HZEROCL"), "snow": ("snowlmt", "SNOWLMT"),
}
AIR = {"t": "T", "relhum": "RELHUM", "u": "U", "v": "V"}
AIR_LEVELS = (925, 850)
PROFILE_LEVELS = (925, 850, 700)
PROFILE_OPTIONAL = {
    "t700": ("T", 700), **{f"fi{level}": ("FI", level) for level in PROFILE_LEVELS}
}


@dataclass
class Field:
    values: np.ndarray
    meta: dict
    units: str
    start: int
    end: int
    run: str | None = None
    level_kind: str | None = None
    level: int | None = None


def field_url(run, hour, name, level=None):
    utc = datetime.strptime(run, "%Y%m%d%H").strftime("%Y-%m-%dT%H") + "%3A00"
    group = name if level is None else f"{name}/lvt1/100/lv1/{level * 100}"
    return f"{BASE_URL}/{group}/r/{utc}/s/PT{hour:03d}H00M.grib2"


def utc_step(value):
    text = str(value)
    if text.endswith("m"):
        minutes = int(text[:-1])
        if minutes % 60:
            raise ValueError(f"Scadenza DWD suboraria inattesa: {value}")
        return minutes // 60
    return int(text.removesuffix("h"))


def read_native(content: bytes):
    if not content.startswith(b"GRIB"):
        raise ValueError("DWD non ha restituito un messaggio GRIB")
    message = ec.codes_new_from_message(content)
    try:
        g = lambda key: ec.codes_get(message, key)
        if g("gridType") != "unstructured_grid":
            raise ValueError("La nuova interfaccia DWD richiede il reticolo ICON nativo")
        n = int(g("numberOfPoints"))
        uuid = str(g("uuidOfHGrid"))
        a = np.asarray(ec.codes_get_values(message))
        if a.size != n:
            raise ValueError("Dimensione della griglia DWD non coerente")
        if g("bitmapPresent"):
            a[a == g("missingValue")] = np.nan
        a[~np.isfinite(a)] = np.nan
        date, hhmm = int(g("dataDate")), int(g("dataTime"))
        if hhmm % 100:
            raise ValueError(f"Ora iniziale DWD suboraria inattesa: {hhmm}")
        return Field(a, {"uuid": uuid, "n": n}, str(g("units")),
                     utc_step(g("startStep")), utc_step(g("endStep")),
                     f"{date:08d}{hhmm // 100:02d}", str(g("typeOfLevel")), int(g("level")))
    finally:
        ec.codes_release(message)


def sphere(lat, lon):
    phi, lam = np.deg2rad(lat), np.deg2rad(lon)
    cosphi = np.cos(phi)
    return np.column_stack((cosphi * np.cos(lam), cosphi * np.sin(lam), np.sin(phi)))


@dataclass
class Regrid:
    native_meta: dict
    meta: dict
    location: np.ndarray
    covered: np.ndarray

    def apply(self, field: Field):
        if field.meta != self.native_meta:
            raise ValueError("Campo e coordinate DWD non hanno la stessa UUID/dimensione")
        values = np.where(self.covered, field.values[self.location], np.nan)
        return Field(values.reshape(self.meta["ny"], self.meta["nx"]), self.meta, field.units, field.start, field.end)


def regrid(latitude, longitude, bounds=BOUNDS):
    if latitude.meta != longitude.meta or latitude.values.shape != longitude.values.shape:
        raise ValueError("Le coordinate DWD non identificano la stessa griglia")
    if "deg" not in latitude.units.lower() or "deg" not in longitude.units.lower():
        raise ValueError("Coordinate DWD non espresse in gradi")
    if not np.all(np.isfinite(latitude.values) & np.isfinite(longitude.values)):
        raise ValueError("Coordinate DWD non finite")
    if not np.all(np.abs(latitude.values) <= 90):
        raise ValueError("Latitudine DWD fuori intervallo")
    west, east, south, north = bounds
    x = np.arange(west, east + GRID_STEP / 2, GRID_STEP)
    y = np.arange(north, south - GRID_STEP / 2, -GRID_STEP)
    xx, yy = np.meshgrid(x, y)
    tree = cKDTree(sphere(latitude.values, longitude.values))
    distance, indices = tree.query(sphere(yy.ravel(), xx.ravel()))
    covered = distance <= 2 * np.sin(GRID_NEIGHBOUR_KM / 6371 / 2)
    if not np.any(covered):
        raise ValueError("Nessuna intersezione con il dominio DWD")
    meta = dict(nx=len(x), ny=len(y), lo1=float(x[0]), la1=float(y[0]),
                lo2=float(x[-1]), la2=float(y[-1]), dx=GRID_STEP, dy=GRID_STEP)
    return Regrid(latitude.meta, meta, indices, covered)


def fetch(url, optional=False):
    for attempt in range(3):
        try:
            headers = {"User-Agent": "SiciliaMeteo-ICON-EU/1.0"}
            with urlopen(Request(url, headers=headers), timeout=35) as response:
                return response.read()
        except HTTPError as exc:
            if exc.code == 404:
                if optional:
                    return None
                raise
            if attempt == 2:
                if optional:
                    return None
                raise
        except (URLError, TimeoutError, RemoteDisconnected, IncompleteRead) as exc:
            if attempt == 2:
                if optional:
                    return None
                exc.add_note(f"Download ICON-EU: {url} (3 tentativi)")
                raise
        time.sleep(2 * (attempt + 1))


def latest_run(now, hours):
    cycle = now.replace(hour=now.hour // 6 * 6, minute=0, second=0, microsecond=0)
    for lag in (0, 6, 12, 18):
        run = (cycle - timedelta(hours=lag)).strftime("%Y%m%d%H")
        probes = [field_url(run, hours, SURFACE[key][1]) for key in ("temp", "tp")]
        if all(fetch(url, optional=True) for url in probes):
            return run
    raise RuntimeError("Nessun ciclo DWD completo nelle ultime 24 ore")


def step_urls(run, hour):
    urls = {key: field_url(run, hour, spec[1]) for key, spec in (SURFACE | OPTIONAL).items()}
    for level in AIR_LEVELS:
        urls.update({f"{key}{level}": field_url(run, hour, name, level) for key, name in AIR.items()})
    urls["fi500"] = field_url(run, hour, "FI", 500)
    urls.update({key: field_url(run, hour, name, level) for key, (name, level) in PROFILE_OPTIONAL.items()})
    return urls


def send_json(path, value):
    path.write_text(json.dumps(value, separators=(",", ":"), allow_nan=False), encoding="utf-8")


def gzip_bytes(path, raw):
    data = gzip.compress(raw, compresslevel=5, mtime=0)
    if len(data) > MAX_STEP_BYTES:
        raise ValueError(f"{path.name}: peso {len(data)} oltre {MAX_STEP_BYTES} byte")
    path.write_bytes(data)


def gzip_json(path, value):
    gzip_bytes(path, json.dumps(value, separators=(",", ":"), allow_nan=False).encode())


def rounded(arr, decimals=0):
    return [float(v) if np.isfinite(v) else None for v in np.round(arr, decimals).ravel()]


def write_msb1(path, meta, arrays, profile=None, fronts=None):
    table, blocks = bytearray(), []
    for key, arr in arrays.items():
        name = key.encode("ascii")
        scale, offset = SCALES[key]
        table += bytes((len(name),)) + name + struct.pack("<ff", scale, offset)
        a = np.asarray(arr).ravel()
        present = np.isfinite(a)
        integers = np.full(a.size, NODATA, dtype="<i2")
        integers[present] = np.clip(np.round((a[present] - offset) / scale), -32000, 32000)
        blocks.append(integers.tobytes())
    weather = b"".join(blocks)
    tail_data = {"meta": meta}
    if profile is not None:
        tail_data["profile"] = profile
    if fronts is not None:
        tail_data["fronts"] = fronts
    tail = json.dumps(tail_data, separators=(",", ":"), allow_nan=False).encode()
    pad = len(table) % 2
    data_offset = 22 + len(table) + pad
    header = struct.pack("<4sBBHHIII", b"MSB1", 1, len(arrays), meta["nx"], meta["ny"],
                         data_offset, data_offset + len(weather), len(tail))
    gzip_bytes(path, header + table + b"\0" * pad + weather + tail)


def precipitation(cur, prev, hour):
    if cur.end != hour:
        raise ValueError("Scadenza TOT_PREC incoerente")
    if hour == 0:
        return np.full_like(cur.values, np.nan)
    if cur.start == hour - CADENCE:
        return np.maximum(cur.values, 0)
    if prev is not None and prev.end == hour - CADENCE and cur.start == prev.start:
        diff = cur.values - prev.values
        return np.where(diff < -.05, np.nan, np.maximum(diff, 0))
    raise ValueError(f"Intervallo TOT_PREC {cur.start}-{cur.end} non ricostruibile")


def coarse_meta(source, stride):
    meta = dict(source)
    meta["nx"] = (meta["nx"] + stride - 1) // stride
    meta["ny"] = (meta["ny"] + stride - 1) // stride
    meta["dx"] *= stride
    meta["dy"] *= stride
    meta["lo2"] = meta["lo1"] + (meta["nx"] - 1) * meta["dx"]
    meta["la2"] = meta["la1"] - (meta["ny"] - 1) * meta["dy"]
    return meta


def vertical_profile(fields):
    """Quote geopotenziali e temperature DWD native, non atmosfera standard."""
    stride = 4
    meta = coarse_meta(fields["ps"].meta, stride)
    levels = PROFILE_LEVELS
    profile = {}
    if all(f"{key}{level}" in fields for level in levels for key in ("t", "fi")):
        surface = fields["ps"].values
        heights, temperatures = [], []
        for level in levels:
            mask = np.isfinite(surface) & (surface >= level * 100)
            altitude = fields[f"fi{level}"].values / 9.80665
            temperature = fields[f"t{level}"].values - 273.15
            heights.append(rounded(np.where(mask, altitude, np.nan)[::stride, ::stride]))
            temperatures.append(rounded(np.where(mask, temperature, np.nan)[::stride, ::stride], 1))
        profile.update(method="DWD geopotential-925-850-700",
                       semantics="model-own-profile-not-standard-lapse-rate",
                       levelsHpa=list(levels), z=heights, t=temperatures)
    if "snow" in fields and fields["snow"].units == "m":
        value = fields["snow"].values
        snow = np.where(value > -900, value, np.nan)[::stride, ::stride]
        if np.any(np.isfinite(snow)):
            profile.update(snowLevelMethod="DWD SNOWLMT", snowLevel=rounded(snow))
    return dict(meta, **profile) if profile else None


def pressure_level(fields, level):
    t, rh, u, v = (fields[f"{key}{level}"].values for key in AIR)
    valid = np.isfinite(fields["ps"].values) & (fields["ps"].values >= level * 100)
    rh = np.clip(rh, 0, 100)
    q = specific_humidity(rh, t, level * 100)
    e = thermo.equivalent_potential_temperature_k(level * 100, t, q)
    w = thermo.wet_bulb_potential_temperature_k(e)
    named = {"t": t - 273.15, "rh": rh, "u": u, "v": v, "thetaE": e, "thetaW": w}
    # Quote su griglia separata a 0,25°: payload JSON compatibile e caricato
    # solo a richiesta, senza raddoppiare le stesse mappe nel livello radice.
    meta = coarse_meta(fields[f"t{level}"].meta, 2)
    return dict(meta, level=f"{level} hPa", **{
        key: rounded(np.where(valid, arr, np.nan)[::2, ::2], 0 if key == "rh" else 1)
        for key, arr in named.items()
    })


def front_stage(run, hours, grid, hsurf, stage, tmp, workers, fetcher):
    """Esegui prima l'analisi del run (servono tutte le ore per il tracking)."""
    from icon_eu_front_native import analyze

    cache = tmp / "front-map-shared"
    cache.mkdir()
    map_urls = {url for hour in range(0, hours + 1, CADENCE) for url in step_urls(run, hour).values()}

    def file(url):
        return cache / hashlib.sha256(url.encode()).hexdigest()

    def front_fetch(url, optional=False):
        blob = fetcher(url, optional=optional)
        if blob and url in map_urls:
            file(url).write_bytes(blob)
        return blob

    def map_fetch(url, optional=False):
        hit = file(url)
        if hit.is_file():
            blob = hit.read_bytes()
            hit.unlink()
            return blob
        return fetcher(url, optional=optional)

    try:
        by_hour, qc = analyze(run, min(hours, FRONT_MAX_HOURS), grid, hsurf, field_url=field_url,
                              read_native=read_native, fetch=front_fetch,
                              workers=max(workers, 10))
        send_json(stage / "front_qc.json", qc)
        available = sum(d["properties"]["analysisStatus"] != "unavailable" for d in by_hour.values())
        print(f"Fronti ICON-EU: {available}/{len(by_hour)} scadenze analizzate", flush=True)
        return by_hour, map_fetch
    except Exception as error:
        # Non attribuire un fronte ad un altro modello/ciclo e non togliere
        # i normali layer meteo se il solo sistema frontale fallisce.
        print(f"::warning::Fronti ICON-EU non disponibili ({error})", flush=True)
        run_time = datetime.strptime(run, "%Y%m%d%H").strftime("%Y-%m-%dT%H:00:00Z")
        send_json(stage / "front_qc.json", {"schemaVersion": 1, "model": "ICON-EU",
                  "runTime": run_time, "analysisStatus": "unavailable", "reason": str(error)})
        return {}, map_fetch


def front_fields(collection, run_time, valid, *, beyond_horizon=False):
    missing = (None, {"frontSource": "ICON-EU", "frontRunTime": run_time,
                      "frontValidTime": valid, "frontAnalysisStatus": "unavailable",
                      "frontAnalysisMessage": (f"Fronti ICON-EU fino a +{FRONT_MAX_HOURS} h."
                                               if beyond_horizon else
                                               "Analisi frontale ICON-EU non disponibile.")})
    if not isinstance(collection, dict) or collection.get("type") != "FeatureCollection":
        return missing
    props = collection.get("properties") or {}
    if (props.get("model") != "ICON-EU" or props.get("source") != "ICON-EU"
            or props.get("runTime") != run_time or props.get("validTime") != valid
            or not isinstance(collection.get("features"), list)):
        return missing
    if props.get("analysisStatus") not in {"unavailable", "fronts-detected", "no-robust-fronts"}:
        return missing
    if not all(isinstance(props.get(name), str) for name in ("method", "level", "analysisMessage")):
        return missing
    return (collection, {"frontSource": "ICON-EU", "frontRunTime": run_time,
                         "frontValidTime": valid, "frontMethod": props["method"],
                         "frontLevel": props["level"], "frontAnalysisStatus": props["analysisStatus"],
                         "frontAnalysisMessage": props["analysisMessage"], "frontFusion": False})


def export(run, output, hours, workers, fetcher=fetch, *, with_fronts=False):
    start = datetime.strptime(run, "%Y%m%d%H").replace(tzinfo=timezone.utc)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "snapshot"
        stage.mkdir(parents=True)
        with ThreadPoolExecutor(max_workers=3) as setup_pool:
            latitude, longitude, hsurf = setup_pool.map(
                lambda name: read_native(fetcher(field_url(run, 0, name))), ("CLAT", "CLON", "HSURF"))
        grid = regrid(latitude, longitude)
        terrain = grid.apply(hsurf)
        by_hour, map_fetch = front_stage(run, hours, grid, hsurf, stage, Path(tmp), workers, fetcher) if with_fronts else ({}, fetcher)
        catalog, previous = [], None
        run_time = start.strftime("%Y-%m-%dT%H:00:00Z")
        front_version = 0
        if with_fronts and any(
            front_fields(by_hour.get(hour), run_time, (start + timedelta(hours=hour)).strftime("%Y-%m-%dT%H:00:00Z"))[1]
            ["frontAnalysisStatus"] != "unavailable" for hour in range(0, hours + 1, CADENCE)
        ):
            front_version = FRONT_DATA_VERSION
        signature = f"-h{hours}" if hours > LEGACY_MAP_MAX_HOURS else ""
        url_prefix = f"runs/{run}{signature}" + (f"-fronts-v{front_version}" if front_version else "")
        terrain_file = "downscaling_terrain.json.gz"
        gzip_json(stage / terrain_file, {"runTime": run_time, "meta": terrain.meta,
                  "terrainHeight": rounded(terrain.values, 1), "source": "DWD ICON-EU HSURF"})
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for hour in range(0, hours + 1, CADENCE):
                def get(item):
                    key, url = item
                    blob = map_fetch(url, optional=key in OPTIONAL or key in PROFILE_OPTIONAL)
                    return key, grid.apply(read_native(blob)) if blob else None
                fields = {k:v for k,v in pool.map(get, step_urls(run, hour).items()) if v is not None}
                if any(f.end != hour for f in fields.values()):
                    raise ValueError("Scadenze DWD non sovrapponibili")
                when = start + timedelta(hours=hour)
                valid = when.strftime("%Y-%m-%dT%H:00:00Z")
                meta = dict(terrain.meta, model="ICON-EU", source="DWD Open Data",
                            nativeSpacingKm=6.5, runTime=run_time,
                            validTime=valid, refTime=valid, leadHours=hour,
                            rainAccumulation="forecast-step", rainWindowHours=CADENCE)
                val = lambda name: fields[name].values
                arrays = dict(temp=val("temp") - 273.15, wind_u=val("u"), wind_v=val("v"),
                              press=val("msl") * .01, cloud=np.clip(val("cloud"), 0, 100),
                              rh=np.clip(100 * thermo.saturation_vapour_pressure_pa(val("dew")) /
                                         thermo.saturation_vapour_pressure_pa(val("temp")), 0, 100),
                              geopot500=val("fi500") / 9.80665,
                              rain=precipitation(fields["tp"], previous, hour))
                previous = fields["tp"]
                if "gust" in fields and fields["gust"].end == hour:
                    arrays["gust"] = val("gust") * 3.6
                    meta["gustWindowHours"] = hour - fields["gust"].start
                step_file, upper_file = f"step_{hour}.bin.gz", f"upper_{hour}.json.gz"
                profile = vertical_profile(fields)
                fronts, front_meta = front_fields(by_hour.get(hour), run_time, valid,
                                                  beyond_horizon=hour > FRONT_MAX_HOURS)
                if with_fronts:
                    meta.update(front_meta, frontMaxLeadHours=min(hours, FRONT_MAX_HOURS))
                write_msb1(stage / step_file, meta, arrays, profile, fronts)
                levels = {str(level): pressure_level(fields, level) for level in AIR_LEVELS}
                gzip_json(stage / upper_file, dict(levels=levels, runTime=run_time,
                                                   validTime=valid, primaryThermalField="thetaW"))
                row = dict(file=f"{url_prefix}/{step_file}", upperFile=f"{url_prefix}/{upper_file}",
                           terrainFile=f"{url_prefix}/{terrain_file}", model="ICON-EU",
                           label=when.strftime("%d/%m %H:00 UTC"), hour=hour, runTime=run_time,
                           validTime=valid, leadHours=hour, storm=False, stormFields=[],
                           hasSnowLevel=bool(profile and "snowLevel" in profile),
                           hasVerticalProfile=bool(profile and "z" in profile), rainWindowHours=CADENCE,
                           upperLevels=list(levels),
                           surfaceFields=list(arrays) if hour > 0 else [name for name in arrays if name != "rain"])
                if with_fronts:
                    row.update(frontDataVersion=front_version,
                               frontMaxLeadHours=min(hours, FRONT_MAX_HOURS),
                               hasFronts=front_meta["frontAnalysisStatus"] != "unavailable",
                               frontQcFile=f"{url_prefix}/front_qc.json")
                storm = {}
                for source, target in (("cape", "cape"), ("freezing", "freezingLevel")):
                    if source not in fields:
                        continue
                    values = np.where(val(source) >= 0, val(source), np.nan)
                    if np.any(np.isfinite(values)):
                        storm[target] = rounded(values)
                if storm:
                    storm_file = f"storm_{hour}.json.gz"
                    gzip_json(stage / storm_file, dict(terrain.meta, runTime=run_time, validTime=valid, **storm))
                    row.update(storm=True, stormFile=f"{url_prefix}/{storm_file}", stormFields=list(storm))
                catalog.append(row)
                print(f"{run} +{hour:02d} h: {terrain.meta['nx']}×{terrain.meta['ny']}", flush=True)
        size = sum(f.stat().st_size for f in stage.iterdir())
        if size > MAX_SNAPSHOT_BYTES:
            raise ValueError(f"Snapshot troppo pesante: {size} byte")
        output_runs = output / "runs"
        output_runs.mkdir(exist_ok=True)
        dest = output / url_prefix
        if dest.exists():
            raise FileExistsError(dest)
        shutil.move(stage, dest)
        send_json(output / "catalog.json.part", catalog)
        (output / "catalog.json.part").replace(output / "catalog.json")
        print(f"Snapshot: {len(catalog)} scadenze, {size / 1e6:.1f} MB compressi", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", help="YYYYMMDDHH UTC; predefinito: ultimo completo")
    parser.add_argument("--output", type=Path, default=Path("data_weather_eu"))
    parser.add_argument("--hours", type=int, default=MAX_HOURS)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--without-fronts", action="store_true", help="solo per prove dell’esportazione mappe")
    args = parser.parse_args()
    if not 0 <= args.hours <= MAX_HOURS or args.hours % CADENCE or not 1 <= args.workers <= 12:
        parser.error(f"hours deve essere multiplo di {CADENCE} fra 0 e {MAX_HOURS}; workers fra 1 e 12")
    if args.run and not re.fullmatch(r"\d{8}(?:00|06|12|18)", args.run):
        parser.error("run non valido")
    run = args.run or latest_run(datetime.now(timezone.utc), args.hours)
    export(run, args.output, args.hours, args.workers, with_fronts=not args.without_fronts)


if __name__ == "__main__":
    main()
