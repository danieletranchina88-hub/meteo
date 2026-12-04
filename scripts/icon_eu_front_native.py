"""Adapter del motore frontale per i GRIB ICON-EU nativi DWD Open Data v1."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from functools import partial

import numpy as np
import xarray as xr

from front_analysis_v12 import FRONT_METHOD as ENGINE_METHOD, IconSynopticFrontAnalyzer
from front_analysis import _rdp
from icon_eu_fronts import _arc_fractions, _piece_length_km, iso_hour, specific_humidity

FRONT_METHOD = ENGINE_METHOD.replace("icon2i", "icon-eu", 1)

# Conserva il passo sinottico dell'analisi precedente, ma usa tutto il
# dominio europeo della mappa. Il reticolo fuori copertura resta NaN.
LEVEL_FIELDS = {"t": ("T", "K"), "rh": ("RELHUM", "%"),
                "u": ("U", "m/s"), "v": ("V", "m/s")}
FIELDS = {f"{key}{level}": (parameter, level, unit)
          for level in (925, 850, 700)
          for key, (parameter, unit) in LEVEL_FIELDS.items()}
FIELDS.update({f"{key}500": (par, 500, "m/s") for key, par in (("u", "U"), ("v", "V"))})
FIELDS.update({
    "fi500": ("FI", 500, "m2/s2"),
    "omega700": ("OMEGA", 700, "Pa/s"),
    "pmsl": ("PMSL", None, "Pa"), "ps": ("PS", None, "Pa"),
    "u10": ("U_10M", None, "m/s"), "v10": ("V_10M", None, "m/s"),
})
UNIT_ALIASES = {
    "K": {"K"}, "%": {"%"},
    "m/s": {"m s**-1", "m s-1", "m/s"},
    "m2/s2": {"m**2 s**-2", "m2 s-2", "m2/s2"},
    "Pa/s": {"Pa s**-1", "Pa s-1", "Pa/s"},
    "Pa": {"Pa"}, "m": {"m"},
}
REQUIRED = {"t850", "rh850", "u850", "v850", "ps"}


def validate_native(field, run, hour, level, expected_unit):
    """Verifica il messaggio, non solo il nome dell'URL, prima di usarlo."""
    if field.run != run or field.start != hour or field.end != hour:
        raise ValueError(f"Ciclo/scadenza incoerenti: {field.run} {field.start}-{field.end}")
    if level is not None and (field.level_kind != "isobaricInhPa" or field.level != level):
        raise ValueError(f"Atteso livello {level} hPa, trovato {field.level_kind} {field.level}")
    if field.units not in UNIT_ALIASES[expected_unit]:
        raise ValueError(f"Atteso {expected_unit}, trovato {field.units}")


def dataset(values, coords, level=None):
    if level is not None:
        coords = dict(coords, isobaricInhPa=float(level))
    dims = ("step", "latitude", "longitude") if values.ndim == 3 else ("latitude", "longitude")
    return xr.Dataset({"field": (dims, values)}, coords=coords)


def collect(run, hours, grid, terrain, *, field_url, read_native, fetch, workers=12):
    """Scarica ogni ora: il tracciamento non va eseguito sui soli passi a 3 h."""
    validate_native(terrain, run, 0, None, "m")
    static = grid.apply(terrain).values.astype("f4")
    latitudes = grid.meta["la1"] - np.arange(grid.meta["ny"]) * grid.meta["dy"]
    longitudes = grid.meta["lo1"] + np.arange(grid.meta["nx"]) * grid.meta["dx"]
    run_time = np.datetime64(datetime.strptime(run, "%Y%m%d%H"), "ns")
    coords = {"latitude": latitudes, "longitude": longitudes,
              "time": run_time, "step": np.arange(hours + 1).astype("timedelta64[h]")}
    cube_shape = (hours + 1, len(latitudes), len(longitudes))
    cubes, missing = {}, {}

    def fetch_key(hour, item):
        key, (parameter, level, unit) = item
        try:
            blob = fetch(field_url(run, hour, parameter, level), optional=key not in REQUIRED)
            if not blob:
                return key, None, "file DWD non disponibile"
            native = read_native(blob)
            validate_native(native, run, hour, level, unit)
            values = grid.apply(native).values
            return key, values, None
        except Exception as error:
            return key, None, str(error)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for hour in range(hours + 1):
            for key, values, issue in pool.map(partial(fetch_key, hour), FIELDS.items()):
                if values is None:
                    if key in REQUIRED:
                        raise ValueError(f"ICON-EU +{hour} h {key}: {issue}")
                    if key not in missing:
                        missing[key] = {"firstMissingHour": hour, "reason": issue}
                        cubes.pop(key, None)
                elif key not in missing:
                    if key not in cubes:
                        cubes[key] = np.empty(cube_shape, dtype="f4")
                    cubes[key][hour] = values
            if hour % 6 == 0:
                print(f"Fronti ICON-EU: campi orari validati fino a +{hour:02d}", flush=True)

    # Specifica da RELHUM e T dello stesso livello (Magnus sull'acqua).
    # Pressione reale PS: nessun punto isobarico sotto la superficie.
    pressure = cubes["ps"]
    for level in (925, 850, 700):
        rh = cubes.pop(f"rh{level}", None)
        temp = cubes.get(f"t{level}")
        if temp is None or rh is None:
            continue
        humidity = np.empty_like(temp)
        for hour in range(hours + 1):
            habitat = np.isfinite(pressure[hour]) & (pressure[hour] >= level * 100)
            temp[hour, ~habitat] = np.nan
            humidity[hour] = specific_humidity(rh[hour], temp[hour], level * 100)
            for wind in (f"u{level}", f"v{level}"):
                if wind in cubes:
                    cubes[wind][hour, ~habitat] = np.nan
        cubes[f"q{level}"] = humidity

    scenery = dataset(static, {key: value for key, value in coords.items() if key != "step"})
    datasets = {key: dataset(values, coords, _level_for(key))
                for key, values in cubes.items() if not key.startswith("rh")}
    datasets["h"] = scenery
    return datasets, missing


def _level_for(key):
    for level in (925, 850, 700, 500):
        if key.endswith(str(level)):
            return level
    return None


def dense_points(feature, meta):
    points = np.asarray(feature["geometry"]["coordinates"], dtype=float)
    if len(points) < 2 or not np.all(np.isfinite(points)):
        return np.empty((0, 2))
    pieces = []
    for a, b in zip(points[:-1], points[1:]):
        segments = int(np.ceil(np.max(np.abs(b - a)) / min(meta["dx"], meta["dy"]) * 2))
        pieces.append(np.linspace(a, b, max(2, segments + 1))[:-1])
    return np.vstack([*pieces, points[-1:]])


def covered_points(points, grid):
    meta = grid.meta
    mask = grid.covered.reshape(meta["ny"], meta["nx"])
    x = np.rint((points[:, 0] - meta["lo1"]) / meta["dx"]).astype(int)
    y = np.rint((meta["la1"] - points[:, 1]) / meta["dy"]).astype(int)
    inside = (x >= 0) & (x < meta["nx"]) & (y >= 0) & (y < meta["ny"])
    inside[inside] = mask[y[inside], x[inside]]
    return inside


def supported_feature(feature, grid):
    points = dense_points(feature, grid.meta)
    return len(points) >= 2 and bool(covered_points(points, grid).all())


def clip_to_coverage(feature, grid, min_km=200.0):
    """Mantiene i tratti coperti, senza collegare i due lati di un vuoto."""
    points = dense_points(feature, grid.meta)
    covered = covered_points(points, grid)
    if len(points) >= 2 and covered.all():
        return [feature]
    fractions = _arc_fractions(points) if len(points) >= 2 else []
    changes = np.diff(np.r_[False, covered, False].astype(int))
    parts = []
    for first, last in zip(np.flatnonzero(changes == 1), np.flatnonzero(changes == -1)):
        piece = points[first:last]
        if len(piece) < 2 or _piece_length_km(piece) < min_km:
            continue
        props = dict(feature.get("properties") or {})
        low, high = float(fractions[first]), float(fractions[last - 1])
        span = max(high - low, 1e-9)
        if isinstance(props.get("segmentTypes"), list):
            segments = []
            for segment in props["segmentTypes"]:
                a = max(float(segment.get("start", 0)), low)
                b = min(float(segment.get("end", 1)), high)
                if b - a > 1e-6:
                    segments.append(dict(segment, start=round((a - low) / span, 3),
                                         end=round((b - low) / span, 3)))
            props["segmentTypes"] = segments
            if segments:
                segments[0]["start"], segments[-1]["end"] = 0.0, 1.0
                spans = {}
                for segment in segments:
                    kind = segment["type"]
                    spans[kind] = spans.get(kind, 0) + segment["end"] - segment["start"]
                if props.get("frontType") != "occluded":
                    props["frontType"] = max(spans, key=spans.get)
        props.update(clippedToDwdCoverage=True, publishedLengthKm=round(_piece_length_km(piece), 1))
        simple = _rdp(piece, 0.025)
        out = {"type": "Feature", "properties": props, "geometry": {
            "type": "LineString", "coordinates": np.round(simple, 4).tolist(),
        }}
        if not supported_feature(out, grid):
            out["geometry"]["coordinates"] = np.round(piece, 4).tolist()
        if supported_feature(out, grid):
            parts.append(out)
    return parts


def analyze(run, hours, grid, terrain, *, field_url, read_native, fetch, workers=12):
    inputs, missing = collect(run, hours, grid, terrain, field_url=field_url,
                              read_native=read_native, fetch=fetch, workers=workers)
    start = datetime.strptime(run, "%Y%m%d%H").replace(tzinfo=timezone.utc)
    get = inputs.get
    engine = IconSynopticFrontAnalyzer(
        inputs["t850"], inputs["q850"], inputs["u850"], inputs["v850"], inputs["h"],
        pressure_path=get("pmsl"),
        lower_temperature_path=get("t925"), lower_humidity_path=get("q925"),
        lower_u_wind_path=get("u925"), lower_v_wind_path=get("v925"),
        upper_temperature_path=get("t700"), upper_humidity_path=get("q700"),
        upper_u_wind_path=get("u700"), upper_v_wind_path=get("v700"),
        mid_u_wind_path=get("u500"), mid_v_wind_path=get("v500"),
        geopotential_500_path=get("fi500"), surface_pressure_path=get("ps"),
        surface_u_wind_path=get("u10"), surface_v_wind_path=get("v10"),
        omega_700_path=get("omega700"), downsample=1,
        method=FRONT_METHOD, source="ICON-EU", tendency_window_hours=3, ml_guidance=None,
        use_threshold_climatology=False,
    )
    try:
        if engine.available_hours != list(range(hours + 1)):
            raise ValueError("Il motore non ha ricevuto tutte le ore contigue")
        by_hour = {}
        for hour in range(0, hours + 1, 3):
            when = iso_hour(start + timedelta(hours=hour))
            item = engine.analyze(hour)
            visible, filtered, clipped = [], 0, 0
            for feature in item["features"]:
                pieces = clip_to_coverage(feature, grid)
                filtered += not pieces
                clipped += bool(pieces and pieces[0] is not feature)
                visible.extend(pieces)
            item["features"] = visible
            item["properties"].update(analysisGridKm=round(engine.dy_km, 1),
                                       analysisGridDegrees=grid.meta["dy"], engineMethod=ENGINE_METHOD, model="ICON-EU",
                                       runTime=iso_hour(start), validTime=when, leadHours=hour,
                                       coverageFilteredFeatures=filtered, coverageClippedFeatures=clipped)
            if filtered or clipped:
                status = "fronts-detected" if visible else "no-robust-fronts"
                item["properties"].update(analysisStatus=status,
                    analysisMessage=f"{len(visible)} strutture frontali entro la copertura DWD.")
            by_hour[hour] = item
        return by_hour, {
            "schemaVersion": 1, "model": "ICON-EU", "runTime": iso_hour(start),
            "method": FRONT_METHOD, "engineMethod": ENGINE_METHOD,
            "analysisBounds": [grid.meta[k] for k in ("lo1", "lo2", "la2", "la1")],
            "analysisGridKm": round(engine.dy_km, 1), "analysisGridDegrees": grid.meta["dy"],
            "sourceCadenceHours": 1,
            "publicationCadenceHours": 3,
            "analysisSummary": dict(engine.analysis_summary or {}),
            "nativeInputRejections": missing,
            "pipelineByHour": {str(h): dict(d) for h, d in engine._pipeline_diag.items()},
        }
    finally:
        engine.close()
