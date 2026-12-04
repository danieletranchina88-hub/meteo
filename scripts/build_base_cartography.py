"""Fondo cartografico europeo a partire da Natural Earth 1:10m.

Installare Shapely 2.x; scaricare i sei file ne_10m_*.geojson dalla cartella
https://github.com/nvkelso/natural-earth-vector/tree/master/geojson
e lanciare: python scripts/build_base_cartography.py --source-dir PERCORSO

Le geometrie statiche sono pubblicate in data_base e non si rigenerano quando
arriva un run. Natural Earth è di pubblico dominio.
"""
import argparse
import gzip
import json
from pathlib import Path

from shapely import make_valid, set_precision, union_all
from shapely.geometry import LineString, Polygon, box, mapping, shape

# Margine oltre il dominio europeo, per non mostrare un bordo artificiale
# mentre si sposta la carta. L'area precisa di previsione è un'altra geometria.
BOX = (-32.6, 22.4, 51.6, 74.6)
ITALIA = (5.0, 35.0, 19.5, 48.5)
PRECISIONE = 0.0001
RIQUADRO = set_precision(box(*BOX), PRECISIONE)


def leggi(cartella, nome):
    with (cartella / f"ne_10m_{nome}.geojson").open(encoding="utf-8") as file:
        return json.load(file)["features"]


def parti(geometria, tipo):
    if geometria.is_empty:
        return
    if geometria.geom_type == tipo:
        yield geometria
    elif hasattr(geometria, "geoms"):
        for figlio in geometria.geoms:
            yield from parti(figlio, tipo)


def tocca(estremi, dominio):
    x0, y0, x1, y1 = estremi
    return x0 <= dominio[2] and x1 >= dominio[0] and y0 <= dominio[3] and y1 >= dominio[1]


def anello_con_dettaglio(anello, tolleranza):
    """Semplifica solo i segmenti europei esterni al riquadro di dettaglio."""
    punti = list(anello.coords)
    if len(punti) <= 5:
        return punti

    def dettaglio(a, b):
        return tocca((min(a[0], b[0]), min(a[1], b[1]),
                      max(a[0], b[0]), max(a[1], b[1])), ITALIA)

    fuori = []
    da = 0
    modo = dettaglio(punti[0], punti[1])
    for i in range(1, len(punti)):
        cambia = i == len(punti) - 1 or dettaglio(punti[i], punti[i + 1]) != modo
        if cambia:
            segmento = punti[da:i + 1]
            if not modo and len(segmento) > 2:
                segmento = list(LineString(segmento).simplify(tolleranza).coords)
            fuori.extend(segmento[1:] if fuori else segmento)
            da, modo = i, not modo
    return fuori if len(fuori) >= 4 else punti


def geometrie(cartella, nome, tipo, tolleranza, tieni=lambda _: True):
    for f in leggi(cartella, nome):
        if not f.get("geometry") or not tieni(f.get("properties") or {}):
            continue
        geometria = shape(f["geometry"])
        if geometria.is_empty or not tocca(geometria.bounds, BOX):
            continue
        if not geometria.is_valid:
            geometria = make_valid(geometria)
        dettagliata = tipo != "Polygon" and tocca(geometria.bounds, ITALIA)
        taglio = geometria.intersection(RIQUADRO)
        if nome == "land":
            # Le coste italiane mantengono tutti i vertici della fonte; si
            # riduce la complessità solo sui segmenti lontani dall'Italia.
            for poligono in parti(taglio, "Polygon"):
                semplificato = Polygon(anello_con_dettaglio(poligono.exterior, tolleranza),
                    [anello_con_dettaglio(r, tolleranza) for r in poligono.interiors])
                if not semplificato.is_valid:
                    semplificato = make_valid(semplificato)
                yield from parti(set_precision(semplificato, PRECISIONE), tipo)
            continue
        if tolleranza and not dettagliata:
            taglio = taglio.simplify(tolleranza, preserve_topology=True)
        yield from parti(set_precision(taglio, PRECISIONE), tipo)


def rank(prop):
    valore = prop.get("SCALERANK", prop.get("scalerank"))
    return valore if isinstance(valore, (int, float)) else 99


def punti(cartella):
    for f in leggi(cartella, "populated_places"):
        p = f.get("properties") or {}
        if not f.get("geometry") or rank(p) > 7:
            continue
        geometria = shape(f["geometry"])
        if geometria.is_empty or not RIQUADRO.covers(geometria):
            continue
        nome = p.get("NAME_IT") or p.get("name_it") or p.get("NAME") or p.get("name")
        if nome:
            yield set_precision(geometria, PRECISIONE), {
                "n": nome, "r": int(rank(p)),
                "pop": int(p.get("POP_MAX", p.get("pop_max")) or 0),
            }


def scrivi(uscita, nome, elementi):
    features = [
        {"type": "Feature", "properties": props, "geometry": mapping(g)}
        for g, props in elementi
    ]
    testo = json.dumps(
        {"type": "FeatureCollection", "features": features},
        separators=(",", ":"), ensure_ascii=False
    ).encode()
    (uscita / f"{nome}.json").write_bytes(testo)
    print(f"{nome:>12s}: {len(features):4d} elementi, {len(testo)//1024:4d} KiB, "
          f"{len(gzip.compress(testo))//1024:3d} KiB gzip")


def build(sorgente, uscita):
    uscita.mkdir(parents=True, exist_ok=True)
    # Costa e mare derivano dalla STESSA terra: niente frange di colori fra
    # maschera marina e linea di costa, né rilievo dipinto sul mare.
    terra = union_all(list(geometrie(sorgente, "land", "Polygon", 0.0065)),
                      grid_size=PRECISIONE)
    # Fuori dal ritaglio geografico conserva il mare uniforme: la
    # batimetria del DEM non deve apparire all'improvviso ai margini.
    mare = set_precision(box(-179.9, -84, 179.9, 84), PRECISIONE).difference(terra)
    costa = terra.boundary.difference(RIQUADRO.boundary)
    for nome, geometria, tipo in (("land", terra, "Polygon"), ("sea", mare, "Polygon"),
                                  ("coast", costa, "LineString")):
        scrivi(uscita, nome, ((g, {}) for g in parti(geometria, tipo)))
    for nome, sorg, tipo, toll, filtro in (
        ("borders", "admin_0_boundary_lines_land", "LineString", 0.004, lambda _: True),
        ("regions", "admin_1_states_provinces_lines", "LineString", 0.004,
         lambda p: p.get("ADM0_A3", p.get("adm0_a3")) == "ITA"),
        ("lakes", "lakes", "Polygon", 0.003, lambda p: rank(p) <= 7),
        ("rivers", "rivers_lake_centerlines", "LineString", 0.006, lambda p: rank(p) <= 6),
    ):
        scrivi(uscita, nome, ((g, {}) for g in geometrie(sorgente, sorg, tipo, toll, filtro)))
    scrivi(uscita, "places", punti(sorgente))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path, default=Path("data_base"))
    args = parser.parse_args()
    build(args.source_dir, args.output)

