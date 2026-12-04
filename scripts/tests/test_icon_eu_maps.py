"""Verifica contratto del catalogo, unità e raster DWD senza rete."""
import gzip
import json
from pathlib import Path
import struct
import sys
import tempfile
from urllib.parse import urlparse
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import process_icon_eu_maps as m

UID = {"uuid": "fixture", "n": 4}


def native(values, units="K", start=0, end=0):
    return m.Field(np.array(values, dtype=float), UID, units, start, end)


def fixture(url, optional=False):
    return url.encode()


def decode(raw):
    url = raw.decode()
    path = urlparse(url).path.split("/")
    name = path[path.index("p") + 1]
    level = int(path[path.index("lv1") + 1]) // 100 if "lv1" in path else None
    h = int(path[-1][2:5])
    value = {"T_2M": 293.15, "TD_2M": 288.15, "U_10M": 5, "V_10M": 2,
             "TOT_PREC": h / 3, "PMSL": 101200, "PS": 97000, "CLCT": 60,
             "VMAX_10M": 12, "CAPE_ML": 1250, "T": 285, "RELHUM": 80,
             "U": 8, "V": 4, "FI": 53936.575, "HSURF": 400, "SNOWLMT": 950, "HZEROCL": 1300}.get(name)
    if name == "CLAT":
        return native([37, 37, 37.125, 37.125], "Degree N")
    if name == "CLON":
        return native([14, 14.125, 14, 14.125], "Degree E")
    assert value is not None, (url, name)
    field = native([value] * 4, units="m" if name in {"SNOWLMT", "HZEROCL"} else "K", end=h)
    if name == "PS":
        field.values[0] = 90000
    return field


g = m.regrid(decode(m.field_url("2026120406", 0, "CLAT").encode()),
             decode(m.field_url("2026120406", 0, "CLON").encode()),
             (14, 14.5, 37, 37.5))
assert g.meta == {"nx": 5, "ny": 5, "lo1": 14., "la1": 37.5, "lo2": 14.5, "la2": 37., "dx": .125, "dy": .125}
assert not g.covered[0] and g.covered[-5]
assert m.field_url("2026120406", 3, "T", 925).endswith("/T/lvt1/100/lv1/92500/r/2026-12-04T06%3A00/s/PT003H00M.grib2")
assert m.utc_step("0m") == 0
assert np.isnan(m.precipitation(native([0], end=0), None, 0)[0])
assert m.precipitation(native([5], end=6), native([2], end=3), 6)[0] == 3
assert m.precipitation(native([4], start=3, end=6), None, 6)[0] == 4
assert np.isnan(m.precipitation(native([1], end=6), native([2], end=3), 6)[0])

with tempfile.TemporaryDirectory() as tmp, patch.object(m, "read_native", decode), patch.object(m, "regrid", return_value=g):
    out = Path(tmp) / "data_weather_eu"
    m.export("2026120406", out, 3, 2, fetcher=fixture)
    catalog = json.loads((out / "catalog.json").read_text())
    assert [r["hour"] for r in catalog] == [0, 3]
    assert catalog[1]["runTime"] == "2026-12-04T06:00:00Z"
    assert catalog[1]["validTime"] == "2026-12-04T09:00:00Z"
    assert catalog[1]["file"] == "runs/2026120406/step_3.bin.gz"
    assert catalog[1]["rainWindowHours"] == 3
    assert catalog[1]["storm"] and catalog[1]["stormFile"].endswith("storm_3.json.gz")
    assert catalog[1]["stormFields"] == ["cape", "freezingLevel"] and catalog[1]["hasSnowLevel"]
    assert "rain" not in catalog[0]["surfaceFields"] and "rain" in catalog[1]["surfaceFields"]
    with gzip.open(out / catalog[1]["stormFile"]) as f:
        assert json.load(f)["freezingLevel"][20] == 1300
    with gzip.open(out / catalog[1]["upperFile"]) as f:
        levels = json.load(f)["levels"]
    i = 20  # 37 N, 14 E: pressione superficiale 900 hPa
    assert levels["925"]["t"][6] is None
    assert np.isclose(levels["850"]["t"][6], 11.9)
    with gzip.open(out / catalog[1]["terrainFile"]) as f:
        assert json.load(f)["terrainHeight"][i] == 400
    with gzip.open(out / catalog[1]["file"]) as f:
        packet = f.read()
    magic, version, fields, nx, ny, begin, end, size = struct.unpack_from("<4sBBHHIII", packet)
    assert (magic, version, fields, nx, ny) == (b"MSB1", 1, 9, 5, 5)
    assert begin % 2 == 0 and end == begin + fields * nx * ny * 2
    raw = struct.unpack_from("<" + "h" * (nx * ny), packet, begin)
    assert raw[0] == m.NODATA and raw[i] == 400  # 20°C / 0.05
    result = json.loads(packet[end:end+size])
    assert result["meta"]["model"] == "ICON-EU"
    assert catalog[1]["hasVerticalProfile"]
    assert result["profile"]["snowLevel"][2] == 950
    assert result["profile"]["z"][0][2] is None
    assert result["profile"]["z"][1][2] == 5500  # fixture FI -> metres
    assert np.isclose(result["profile"]["t"][1][2], 11.9)

print("PASS: URL DWD, copertura, griglia, quote, intervalli pioggia, update atomico, catalogo e decodifica MSB1")
