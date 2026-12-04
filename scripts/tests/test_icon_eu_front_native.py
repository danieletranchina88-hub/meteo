"""Contratto del nuovo adattatore: ore native, copertura e metadati."""
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import icon_eu_front_native as front
import process_icon_eu_maps as maps

RUN = "2026120406"
F = maps.Field(np.array([2.]), {}, "m s**-1", 3, 3, RUN, "isobaricInhPa", 850)
front.validate_native(F, RUN, 3, 850, "m/s")
for test in ((RUN, 2, 850, "m/s"), (RUN, 3, 925, "m/s"),
             ("2026120400", 3, 850, "m/s"), (RUN, 3, 850, "Pa")):
    try:
        front.validate_native(F, *test)
    except ValueError:
        pass
    else:
        raise AssertionError(test)

meta = {"lo1": 10., "la1": 51., "dx": .125, "dy": .125, "nx": 5, "ny": 3}
covered = np.ones(15, dtype=bool)
covered[7] = False  # il segmento lungo attraversa una cella fuori copertura
grid = maps.Regrid({}, meta, np.arange(15), covered)
def line(a, b):
    return {"geometry": {"type": "LineString", "coordinates": [a, b]}}

assert not front.supported_feature(line([10., 50.875], [10.5, 50.875]), grid)
assert not front.supported_feature(line([9.5, 51.], [10.5, 51.]), grid)
assert front.supported_feature(line([10., 51.], [10.5, 51.]), grid)
broken = line([10., 50.875], [10.5, 50.875])
broken["properties"] = {"frontType": "warm", "segmentTypes": [
    {"type": "warm", "start": 0, "end": 0.5}, {"type": "cold", "start": 0.5, "end": 1}]}
pieces = front.clip_to_coverage(broken, grid, min_km=0.)
assert len(pieces) == 2, pieces
assert all(front.supported_feature(piece, grid) for piece in pieces)
assert [piece["properties"]["frontType"] for piece in pieces] == ["warm", "cold"]

run_time, valid = "2026-12-04T06:00:00Z", "2026-12-04T09:00:00Z"
missing, meta = maps.front_fields(None, run_time, valid)
assert missing is None and meta["frontAnalysisStatus"] == "unavailable"
assert meta["frontRunTime"] == run_time and meta["frontValidTime"] == valid
result = {"type": "FeatureCollection", "features": [], "properties": {
    "method": front.FRONT_METHOD, "level": "850 hPa", "analysisStatus": "no-robust-fronts", 
    "model": "ICON-EU", "source": "ICON-EU", "runTime": run_time, "validTime": valid,
    "analysisMessage": "Nessun fronte robusto"
}}
available, meta = maps.front_fields(result, run_time, valid)
assert available is result and meta["frontAnalysisStatus"] == "no-robust-fronts"
assert meta["frontSource"] == "ICON-EU" and meta["frontFusion"] is False
assert maps.FRONT_DATA_VERSION == 2  # URL distinto dallo snapshot v1
for key, value in (("model", "ICON-2I"), ("source", "ICON-2I"), ("runTime", valid), ("validTime", run_time)):
    candidate = dict(result, properties=dict(result["properties"], **{key: value}))
    item, fallback = maps.front_fields(candidate, run_time, valid)
    assert item is None and fallback["frontAnalysisStatus"] == "unavailable"

print("PASS: run/scadenza/livello/unità, copertura e distinzione fra assente e nessun fronte")
