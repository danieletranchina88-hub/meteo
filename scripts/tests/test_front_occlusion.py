"""Synthetic verification of occlusion detection (front_occlusion.py).

A) an idealised occluding wave (a real MSLP low with a cold and a warm front
   meeting at a triple point displaced from the low, the cold front wrapping
   back to the centre) -> the wrapped branch is flagged as occluded;
B) an isolated cold front with no low and no warm front -> nothing occluded;
C) an open wave (cold + warm fronts both starting AT the low, no wrapped
   branch) -> not occluded.
"""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import front_occlusion as focc

LON = np.arange(6.0, 20.01, 0.2)
LAT = np.arange(38.0, 48.01, 0.2)
LONG, LATG = np.meshgrid(LON, LAT)

ok = True


def low_field(lon0, lat0, depth=8.0, radius_deg=3.0):
    """A gaussian MSLP low centred at (lon0, lat0)."""
    r2 = ((LONG - lon0) / radius_deg) ** 2 + ((LATG - lat0) / radius_deg) ** 2
    return 1015.0 - depth * np.exp(-r2)


def polyline(points, n=40):
    points = np.asarray(points, dtype=float)
    seg = np.r_[0.0, np.cumsum(np.hypot(*np.diff(points, axis=0).T))]
    t = np.linspace(0, seg[-1], n)
    return np.column_stack((np.interp(t, seg, points[:, 0]),
                            np.interp(t, seg, points[:, 1])))


# A) occluding wave --------------------------------------------------------
low_lon, low_lat = 12.0, 44.0
pressure = low_field(low_lon, low_lat)
# cold front: SW far end -> triple point (12.5, 43) -> wraps to the low
cold = polyline([(8.5, 40.5), (10.5, 42.0), (12.5, 43.0),
                 (12.3, 43.5), (12.0, 44.0)])
# warm front: triple point -> east
warm = polyline([(12.5, 43.0), (14.5, 43.2), (17.0, 43.4)])
features = [{"coordinates": cold, "frontType": "cold"},
            {"coordinates": warm, "frontType": "warm"}]
occ = focc.detect_occlusion(features, pressure, LON, LAT)
print(f"A) onda in occlusione: {len(occ)} occlusioni")
if occ:
    o = occ[0]
    print(f"   wrapKm={o['wrapKm']} triple={o['triplePoint']} "
          f"low={o['low']['pressure']:.0f}hPa junction={o['junctionKm']}km")
if not occ:
    print("   FAIL: l'onda in occlusione non e' riconosciuta"); ok = False

# B) isolated cold front, flat pressure ------------------------------------
flat = np.full_like(pressure, 1013.0)
occ_b = focc.detect_occlusion(
    [{"coordinates": cold, "frontType": "cold"}], flat, LON, LAT)
print(f"B) fronte freddo isolato: {len(occ_b)} occlusioni (atteso 0)")
if occ_b:
    print("   FAIL: falsa occlusione senza minimo/fronte caldo"); ok = False

# C) open wave: both fronts start AT the low, no wrapped branch ------------
cold_open = polyline([(8.5, 40.5), (10.2, 42.2), (12.0, 44.0)])   # ends at low
warm_open = polyline([(12.0, 44.0), (14.5, 44.0), (17.0, 44.0)])  # starts at low
occ_c = focc.detect_occlusion(
    [{"coordinates": cold_open, "frontType": "cold"},
     {"coordinates": warm_open, "frontType": "warm"}],
    low_field(low_lon, low_lat), LON, LAT)
print(f"C) onda aperta (non occlusa): {len(occ_c)} occlusioni (atteso 0)")
if occ_c:
    print("   FAIL: onda aperta scambiata per occlusione"); ok = False

# C2) A crossing internal to both lines is NOT a triple point. The
# old nearest-pair method turned the cold arm into a false occlusion.
through = polyline([(9.5, 43.0), (12.5, 43.0), (17.0, 43.4)])
crossing = focc.detect_occlusion(
    [{"coordinates": cold, "frontType": "cold"},
     {"coordinates": through, "frontType": "warm"}], pressure, LON, LAT)
if crossing:
    print("   FAIL: incrocio interno scambiato per tripla giunzione"); ok = False

# C2b) Old 170 km tolerance also connected two clearly separated arms.
for wrong in ([(13.5, 43), (15.5, 43.2), (18, 43.4)],
              [(12.5, 43), (12.3, 43.7), (12.7, 45)]):
    impostor = focc.detect_occlusion(
        [{"coordinates": cold, "frontType": "cold"},
         {"coordinates": polyline(wrong), "frontType": "warm"}], pressure, LON, LAT)
    if impostor:
        print("   FAIL: rami separati o quasi paralleli uniti artificialmente"); ok = False

# C3) The same real candidate must not depend on feature order or the
# digitization orientation. This also tests the physical warm branch sign.
reversed_inputs = focc.detect_occlusion(
    [{"coordinates": warm[::-1], "frontType": "warm"},
     {"coordinates": cold[::-1], "frontType": "cold"}], pressure, LON, LAT)
if not (len(reversed_inputs) == 1
        and np.allclose(reversed_inputs[0]["triplePoint"], occ[0]["triplePoint"])
        and reversed_inputs[0]["warmOutwardSign"] == -1):
    print("   FAIL: giunzione dipendente dall’orientamento della linea"); ok = False

# D) Sottotipi fisici: i due serbatoi freddi sono a nord di due
# rami semplificati; il settore caldo è a sud, da entrambi i lati.
branches = (np.array([[12.0, 44.0], [8.5, 44.0]]),
            np.array([[12.0, 44.0], [16.2, 44.0]]))

def reservoirs(behind, ahead):
    theta_v = np.where(LATG < 44.0, 306.0, np.where(LONG < 12.0, behind, ahead))
    theta_w = np.where(LATG < 44.0, 292.0, np.where(LONG < 12.0, 285.0, 283.0))
    return theta_v, theta_w

for name, lower, middle, expected in (
    ("occlusione fredda", (292.0, 297.0), (294.0, 297.0), "cold-type"),
    ("occlusione calda", (298.0, 294.0), (300.0, 296.0), "warm-type"),
    ("livelli in disaccordo", (292.0, 297.0), (300.0, 296.0), "undetermined"),
    ("densità e stabilità in conflitto", (292.0, 297.0), (295.0, 302.0), "undetermined"),
    ("contrasto troppo debole", (295.8, 296.0), (297.0, 298.0), "undetermined"),
):
    diagnosis = focc.classify_occlusion_subtype(
        *branches, {925: reservoirs(*lower), 850: reservoirs(*middle)}, LON, LAT
    )
    print(f"D) {name}: {diagnosis['subtype']} {diagnosis['temperatureContrastK']}")
    if diagnosis["subtype"] != expected:
        ok = False

t850, w850 = reservoirs(294.0, 297.0)
t925, w925 = reservoirs(292.0, 297.0)
t925[LATG > 44.0] = np.nan  # livello sotto il terreno o non disponibile
missing = focc.classify_occlusion_subtype(
    *branches, {925: (t925, w925), 850: (t850, w850)}, LON, LAT
)
if missing["subtype"] != "undetermined" or "925" in missing["temperatureContrastK"]:
    print("   FAIL: inferenza su un serbatoio non osservabile dal modello"); ok = False

# Due offset presso la stessa stazione non fanno due stazioni indipendenti.
short_branch = np.array([[12.0, 44.0], [10.1, 44.0]])
limited = focc.classify_occlusion_subtype(
    short_branch, branches[1], {925: reservoirs(292.0, 297.0), 850: reservoirs(294.0, 297.0)}, LON, LAT
)
if limited["subtypeStatus"] != "insufficient-collocated-support":
    print("   FAIL: supporto spaziale non indipendente"); ok = False

# La topologia passa al prodotto senza appropriarsi della direzione
# del fronte freddo genitore; senza profili il sottotipo resta ignoto.
from front_analysis_v12 import IconSynopticFrontAnalyzer

analyzer = IconSynopticFrontAnalyzer.__new__(IconSynopticFrontAnalyzer)
analyzer.datasets = {}
analyzer.longitudes, analyzer.latitudes = LON, LAT
analyzer._pressure_hpa = lambda hour: pressure
events = {0: [(cold, {"frontType": "cold", "motionKmh": 29.0, "motionBearingDeg": 90.0}),
              (warm, {"frontType": "warm"})]}
counter = analyzer._apply_occlusions(events)
wrapped = [props for _, props in events[0] if props["frontType"] == "occluded"]
if (counter != 1 or len(wrapped) != 1 or wrapped[0]["occlusion"]["subtype"] != "undetermined"
        or wrapped[0]["motionKmh"] is not None or wrapped[0]["motionBearingDeg"] is not None):
    print("   FAIL: metadati dell’occlusione ereditati o ambigui"); ok = False

# Moto EST a ~16 km/h: il centro dell’arco e la tripla giunzione
# confermano la stessa traslazione. Una tripla incoerente non dà un vettore.
arc = np.array([[11.0, 43.1], [11.3, 43.7], [11.9, 44.1], [12.4, 44.4]])
def cases(bad=False):
    return {i: [(arc + [i * 0.20, 0.0], {
        "frontType": "occluded", "trackId": 177, "occlusion": {
            "coldTrackId": 101, "warmTrackId": 102,
            "triplePoint": [11.0 + i * (-0.20 if bad else 0.20), 43.1]
        }
    })] for i in range(3)}
moving = cases()
focc.attach_occlusion_motion(moving)
vector = moving[1][0][1]["occlusion"].get("motion") or {}
if not (85 < vector.get("bearingDeg", -1) < 95 and 14 < vector.get("speedKmh", -1) < 18):
    print("   FAIL: la traslazione confermata non viene ricostruita"); ok = False
if "motion" in moving[0][0][1]["occlusion"]:
    print("   FAIL: manca il controllo ai bordi temporali"); ok = False
conflict = cases(bad=True)
focc.attach_occlusion_motion(conflict)
if "motion" in conflict[1][0][1]["occlusion"]:
    print("   FAIL: moto pubblicato nonostante giunzione incoerente"); ok = False

print("\nESITO:", "SUPERATO" if ok else "DA RIVEDERE")
raise SystemExit(0 if ok else 1)
