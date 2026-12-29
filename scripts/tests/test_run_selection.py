"""Il catalogo opendata di MeteoHub puo' restare fermo mentre la directory
NWP pubblica gia' run piu' nuovi: il sito ha continuato a rieseguire con
successo un run vecchio di 43 ore, perche' get_latest_run_files() guardava
solo il catalogo. Queste prove fissano il confronto fra le due fonti.
"""
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import process_data


def _risposta(status_code=200, json_body=None, text=""):
    risposta = Mock()
    risposta.status_code = status_code
    risposta.text = text
    if json_body is not None:
        risposta.json.return_value = json_body
    if status_code >= 400:
        risposta.raise_for_status.side_effect = Exception(f"HTTP {status_code}")
    else:
        risposta.raise_for_status.return_value = None
    return risposta


CATALOGO_FERMO = [
    {"date": "2026-09-18", "run": "12:00", "filename": "aggregato-18-12.grib"},
    {"date": "2026-09-18", "run": "00:00", "filename": "aggregato-18-00.grib"},
]

DIRECTORY_HTML = """<pre>
<a href="../">../</a>
<a href="2026091812/">2026091812/</a>
<a href="2026091900/">2026091900/</a>
<a href="2026091912/">2026091912/</a>
<a href="2026092000/">2026092000/</a>
</pre>"""


def _instrada(catalogo_json, marker_ok_tags):
    """Router comune: GET sul catalogo o sulla directory, HEAD sul marker."""

    def get(url, timeout=None):
        if url == process_data.API_LIST_URL:
            return _risposta(json_body=catalogo_json)
        if url == f"{process_data.NWP_DIRECT_BASE}/{process_data.NWP_DIRECTORY_ID}/":
            return _risposta(text=DIRECTORY_HTML)
        raise AssertionError(f"GET inatteso: {url}")

    def head(url, timeout=None, allow_redirects=True):
        tag_atteso_ok = any(tag in url for tag in marker_ok_tags)
        return _risposta(status_code=200 if tag_atteso_ok else 404)

    return get, head


def test_directory_piu_recente_del_catalogo_vince():
    # Catalogo fermo al run delle 12 del 18; la directory ha gia' il 20 alle 00.
    get, head = _instrada(CATALOGO_FERMO, marker_ok_tags=["2026092000"])
    with patch("process_data.requests.get", side_effect=get), \
         patch("process_data.requests.head", side_effect=head):
        run_dt, file_list, source = process_data.get_latest_run_files()

    assert source == "nwp-direct"
    assert run_dt == datetime(2026, 9, 20, 0, tzinfo=timezone.utc)
    assert file_list == ["__nwp_direct__"]


def test_catalogo_vince_quando_e_gia_allineato():
    # Il catalogo ha gia' il run piu' recente della directory: nessun motivo
    # di pagare il costo di sette download separati invece di uno solo.
    catalogo_aggiornato = [
        {"date": "2026-09-20", "run": "00:00", "filename": "aggregato-20-00.grib"},
    ]
    get, head = _instrada(catalogo_aggiornato, marker_ok_tags=["2026092000"])
    with patch("process_data.requests.get", side_effect=get), \
         patch("process_data.requests.head", side_effect=head):
        run_dt, file_list, source = process_data.get_latest_run_files()

    assert source == "catalog"
    assert run_dt == datetime(2026, 9, 20, 0, tzinfo=timezone.utc)
    assert file_list == ["aggregato-20-00.grib"]


def test_catalogo_vince_se_piu_recente_della_directory():
    # Caso limite ma non impossibile: il catalogo puo' anche essere avanti.
    catalogo_avanti = [
        {"date": "2026-09-20", "run": "12:00", "filename": "aggregato-20-12.grib"},
    ]
    get, head = _instrada(catalogo_avanti, marker_ok_tags=["2026092000"])
    with patch("process_data.requests.get", side_effect=get), \
         patch("process_data.requests.head", side_effect=head):
        run_dt, file_list, source = process_data.get_latest_run_files()

    assert source == "catalog"
    assert run_dt == datetime(2026, 9, 20, 12, tzinfo=timezone.utc)


def test_cartella_senza_t2m_ancora_in_scrittura_viene_scartata():
    # La cartella 2026092000 compare nell'elenco ma MeteoHub non ha ancora
    # finito di scriverci dentro: niente marker T_2M, si scende al run prima.
    get, head = _instrada(CATALOGO_FERMO, marker_ok_tags=["2026091912"])
    with patch("process_data.requests.get", side_effect=get), \
         patch("process_data.requests.head", side_effect=head):
        run_dt, file_list, source = process_data.get_latest_run_files()

    assert source == "nwp-direct"
    assert run_dt == datetime(2026, 9, 19, 12, tzinfo=timezone.utc)


def test_catalogo_irraggiungibile_usa_comunque_la_directory():
    def get(url, timeout=None):
        if url == process_data.API_LIST_URL:
            raise ConnectionError("MeteoHub non risponde")
        if url == f"{process_data.NWP_DIRECT_BASE}/{process_data.NWP_DIRECTORY_ID}/":
            return _risposta(text=DIRECTORY_HTML)
        raise AssertionError(f"GET inatteso: {url}")

    def head(url, timeout=None, allow_redirects=True):
        return _risposta(status_code=200 if "2026092000" in url else 404)

    with patch("process_data.requests.get", side_effect=get), \
         patch("process_data.requests.head", side_effect=head):
        run_dt, file_list, source = process_data.get_latest_run_files()

    assert source == "nwp-direct"
    assert run_dt == datetime(2026, 9, 20, 0, tzinfo=timezone.utc)


def test_nessuna_fonte_disponibile_non_pubblica_nulla():
    def get(url, timeout=None):
        raise ConnectionError("MeteoHub irraggiungibile")

    with patch("process_data.requests.get", side_effect=get):
        run_dt, file_list, source = process_data.get_latest_run_files()

    assert run_dt is None
    assert file_list == []


class ArchiveReached(Exception):
    """Sentinel for entering ordinary processing without downloading data."""


def _check_processor(minimum, selected, files, source, should_proceed, expected_error=None):
    with patch.dict(os.environ, {"CICLO_ATTESO": minimum}), \
         patch.object(process_data, "get_latest_run_files", return_value=(selected, files, source)) as selector, \
         patch.object(process_data.RawGribArchive, "from_environment", side_effect=ArchiveReached) as archive, \
         patch.object(process_data, "collect_observations") as observations, \
         patch.object(process_data.os, "makedirs") as mkdir, \
         patch.object(process_data.shutil, "rmtree") as remove, \
         patch.object(process_data, "download_surface_fields_direct") as direct_download:
        try:
            process_data.process_data()
        except ArchiveReached:
            assert should_proceed, "un ciclo vecchio è entrato nell'elaborazione"
            archive.assert_called_once_with(run_time=process_data.iso_z(selected))
        except SystemExit as error:
            assert not should_proceed, "un ciclo valido è stato respinto"
            assert error.code != 0, "il ciclo automatico assente deve fallire"
            assert expected_error in str(error), str(error)
            archive.assert_not_called()
        else:
            raise AssertionError("il processore non ha né respinto né iniziato il ciclo")
        if expected_error == "CICLO_ATTESO non valido":
            selector.assert_not_called()
        else:
            selector.assert_called_once_with()
        observations.assert_not_called()
        mkdir.assert_not_called()
        remove.assert_not_called()
        direct_download.assert_not_called()


def test_minimo_automatico_ferma_cicli_vecchi_e_assenti():
    expected = "2026-09-20T00:00:00Z"
    for selected, files, source in [
        (datetime(2026, 9, 19, 12, tzinfo=timezone.utc), ["old.grib"], "catalog"),
        (datetime(2026, 9, 19, 12, tzinfo=timezone.utc), ["__nwp_direct__"], "nwp-direct"),
        (None, [], "catalog"),
        (datetime(2026, 9, 20, 0, tzinfo=timezone.utc), [], "catalog"),
    ]:
        _check_processor(expected, selected, files, source, False, "Mantengo i dati pubblicati")


def test_minimo_automatico_lascia_avanzare_ciclo_esatto_o_piu_recente():
    expected = "2026-09-20T00:00:00Z"
    for hour in (0, 12):
        for source, files in (("catalog", ["ok.grib"]), ("nwp-direct", ["__nwp_direct__"])):
            _check_processor(expected, datetime(2026, 9, 20, hour, tzinfo=timezone.utc), files, source, True)


def test_senza_minimo_automatico_la_selezione_manuale_resta_invariata():
    selected = datetime(2026, 9, 19, 12, tzinfo=timezone.utc)
    _check_processor("", selected, ["old.grib"], "catalog", True)
    with patch.dict(os.environ, {"CICLO_ATTESO": ""}), \
         patch.object(process_data, "get_latest_run_files", return_value=(None, [], "catalog")), \
         patch.object(process_data.RawGribArchive, "from_environment") as archive:
        try:
            process_data.process_data()
        except SystemExit as error:
            assert error.code == 0
        else:
            raise AssertionError("uscita manuale assente")
        archive.assert_not_called()


def test_minimo_non_valido_fallisce_prima_della_selezione():
    for value in ("sbagliato", "2026-02-30T00:00:00Z", "2026-09-20T06:00:00Z", "2026-09-20T00:00:00", "2026-09-20T00:00:00+00:00"):
        _check_processor(value, None, [], "catalog", False, "CICLO_ATTESO non valido")


if __name__ == "__main__":
    test_directory_piu_recente_del_catalogo_vince()
    test_catalogo_vince_quando_e_gia_allineato()
    test_catalogo_vince_se_piu_recente_della_directory()
    test_cartella_senza_t2m_ancora_in_scrittura_viene_scartata()
    test_catalogo_irraggiungibile_usa_comunque_la_directory()
    test_nessuna_fonte_disponibile_non_pubblica_nulla()
    test_minimo_automatico_ferma_cicli_vecchi_e_assenti()
    test_minimo_automatico_lascia_avanzare_ciclo_esatto_o_piu_recente()
    test_senza_minimo_automatico_la_selezione_manuale_resta_invariata()
    test_minimo_non_valido_fallisce_prima_della_selezione()
    print("Run-selection tests passed")
