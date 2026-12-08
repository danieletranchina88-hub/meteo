"""Verifica il nuovo orizzonte con la stessa simulazione dati DWD dei test mappe."""
import gzip
from http.client import IncompleteRead, RemoteDisconnected
import json
from pathlib import Path
import struct
import sys
import tempfile
from urllib.error import HTTPError
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent / "tests"))
from test_icon_eu_maps import decode, fixture, g, m

RUN = "2026120406"
RUN_TIME = "2026-12-04T06:00:00Z"


def fronts(run, hours, grid, terrain, *, field_url, read_native, fetch, workers):
    assert (run, hours) == (RUN, 78)
    collections = {
        h: {"type": "FeatureCollection", "features": [], "properties": {
            "analysisStatus": "no-robust-fronts", "analysisMessage": "Nessun fronte robusto",
            "model": "ICON-EU", "source": "ICON-EU", "runTime": RUN_TIME,
            "validTime": "2026-12-07T12:00:00Z", "method": "test", "level": "850 hPa",
        }} for h in (78,)
    }
    return collections, {"schemaVersion": 1, "model": "ICON-EU", "runTime": RUN_TIME}


def packet(path):
    with gzip.open(path) as f:
        data = f.read()
    _, _, _, _, _, _, end, size = struct.unpack_from("<4sBBHHIII", data)
    return json.loads(data[end:end + size])


def missing_final_pressure(url, optional=False):
    if "/PMSL/" in url and url.endswith("/PT120H00M.grib2"):
        raise HTTPError(url, 404, "campo non ancora disponibile", {}, None)
    return fixture(url, optional=optional)


with tempfile.TemporaryDirectory() as tmp, patch.object(m, "read_native", decode), \
        patch.object(m, "regrid", return_value=g), patch("icon_eu_front_native.analyze", fronts):
    out = Path(tmp) / "data_weather_eu"
    m.export(RUN, out, 72, 2, fetcher=fixture)
    legacy = (out / "catalog.json").read_bytes()
    try:
        m.export(RUN, out, m.MAX_HOURS, 2, fetcher=missing_final_pressure, with_fronts=True)
    except HTTPError:
        pass
    else:
        raise AssertionError("Il catalogo incompleto non deve essere pubblicato")
    assert (out / "catalog.json").read_bytes() == legacy
    assert {p.name for p in (out / "runs").iterdir()} == {RUN}

    m.export(RUN, out, m.MAX_HOURS, 2, fetcher=fixture, with_fronts=True)
    catalog = json.loads((out / "catalog.json").read_text())
    assert [r["leadHours"] for r in catalog] == list(range(0, 121, 3))
    assert {r["rainWindowHours"] for r in catalog} == {3}
    assert catalog[26]["hasFronts"] is True
    assert catalog[26]["frontMaxLeadHours"] == 78
    assert catalog[27]["hasFronts"] is False
    last = catalog[-1]
    assert last["validTime"] == "2026-12-09T06:00:00Z"
    assert last["file"] == f"runs/{RUN}-h120-fronts-v2/step_120.bin.gz"
    assert last["frontDataVersion"] == 2 and last["frontMaxLeadHours"] == 78
    assert last["hasFronts"] is False and "rain" in last["surfaceFields"]
    assert last["upperLevels"] == ["925", "850"] and last["hasSnowLevel"]
    result = packet(out / last["file"])
    assert "fronts" not in result and result["meta"]["frontAnalysisStatus"] == "unavailable"
    assert result["meta"]["frontAnalysisMessage"] == "Fronti ICON-EU fino a +78 h."
    for row in catalog:
        for key in ("file", "upperFile", "terrainFile", "frontQcFile", "stormFile"):
            assert (out / row[key]).is_file(), (row["leadHours"], key)
    assert (out / f"runs/{RUN}/step_72.bin.gz").is_file()

def check_download_retries():
    url = m.field_url(RUN, 57, "T_2M")
    response = MagicMock()
    response.__enter__.return_value.read.return_value = b"grib"
    with patch.object(m, "urlopen", side_effect=[RemoteDisconnected(), response]) as open_url, \
            patch.object(m.time, "sleep") as pause:
        assert m.fetch(url) == b"grib"
        assert open_url.call_count == 2
        pause.assert_called_once_with(2)

    with patch.object(m, "urlopen", side_effect=IncompleteRead(b"partial", 1)) as open_url, \
            patch.object(m.time, "sleep") as pause:
        try:
            m.fetch(url)
        except IncompleteRead as exc:
            assert url in exc.__notes__[0]
        else:
            raise AssertionError("Un campo obbligatorio incompleto deve fallire")
        assert open_url.call_count == 3
        assert [c.args for c in pause.call_args_list] == [(2,), (4,)]

    with patch.object(m, "urlopen", side_effect=RemoteDisconnected()) as open_url, \
            patch.object(m.time, "sleep"):
        assert m.fetch(url, optional=True) is None
        assert open_url.call_count == 3

    for optional in (False, True):
        status = HTTPError(url, 404, "non disponibile", {}, None)
        with patch.object(m, "urlopen", side_effect=status) as open_url, \
                patch.object(m.time, "sleep") as pause:
            try:
                assert m.fetch(url, optional=optional) is None and optional
            except HTTPError as exc:
                assert not optional and exc.code == 404
            assert open_url.call_count == 1
            pause.assert_not_called()


check_download_retries()
print("PASS: tentativi limitati con disconnessione o risposta incompleta; 404 invariato")
print("PASS: +120 h, fronti distinti fino a +78 h, URL immutabili, catalogo atomico e 41 scadenze")
