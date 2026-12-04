# Fronti ICON‑EU: confronto pilota con l’analisi al suolo DWD

**Ciclo ICON‑EU:** 4 dicembre 2026 06 UTC. **Ore valide:** 06 e 12 UTC
(+0 e +6). Campione reale con 10 scadenze orarie, da +0 a +9; le carte
pubblicate sono ogni 3 ore. Diagnosi sulla griglia 0,125° (13,9 km nominali
meridionali), nell’inviluppo 20° O–45° E, 31–69° N, e solo dove la griglia
DWD copre il punto. La sigla interna storica del motore non identifica il
modello sorgente: il campo `source` di questo campione è `ICON-EU`.

## Riferimento e metodo

Carte DWD al suolo [06 UTC](https://opendata.dwd.de/weather/charts/analysis/Z__C_EDZW_20261204081717_tka01%2Cana_bwkman_dwdna_O_000000_000000_202612040600_WV12.png)
e [12 UTC](https://opendata.dwd.de/weather/charts/analysis/Z__C_EDZW_20261204142300_tka01%2Cana_bwkman_dwdna_O_000000_000000_202612041200_WV12.png),
ora **valida** stampata sulla carta; non l’ora di emissione del file.
Attribuzione: Deutscher Wetterdienst. Nessuna immagine DWD ripubblicata.

Assi delle linee e classi tracciati a mano senza vedere il risultato
ICON‑EU. Georeferenziazione approssimata con una proiezione polare adattata
alla costa vettoriale del sito, poi ritaglio all’inviluppo diagnostico.
Residuo dell’adattamento alla costa, su immagine di lavoro larga 1600 px:
mediana 1,3 px, 90º percentile 4,9 px. Non è un errore assoluto certificato:
nell’area di confronto vale un’incertezza dell’ordine di alcune decine di km,
oltre all’incertezza dell’analista e della collocazione del fronte al suolo.
Le quote isobariche usate dal motore non sono la verità osservata al suolo.

Confronto delle linee ricampionate ogni ~9 km: distanza ortodromica minima
fra ciascun punto e l’altra linea, in **entrambi** i sensi. La coincidenza
del segmento corto non basta a dire che il fronte sia stato trovato per
intero. Riportiamo in tabella la quota della linea DWD e della linea
candidata entro 100 km, rispettivamente. Le linee al margine del dominio
e i tratti di riferimento sotto 100 km non sono usati come casi autonomi.

## Risultato del campione

| Ora valida | Riferimento | Risultato sullo stesso UTC |
|---|---|---|
| 06 UTC | Freddo atlantico, da circa 20° O/51° N verso il Mare di Norvegia | Nessuna linea modellata comparabile. |
| 06 UTC | Tratto caldo norvegese in dominio, circa 13–16° E/67–69° N | Nessuna linea comparabile; non valida una classe calda. |
| 06 UTC | Occlusione orientale, dalla Russia occidentale verso Romania/Bulgaria e il settore del Mar Nero | Parziale sovrapposizione con linea classificata prevalentemente fredda, non occlusa: circa 23% DWD e 45% candidata entro 100 km. |
| 12 UTC | Freddo atlantico, da circa 20° O/48° N verso il Mare di Norvegia | Classe fredda coerente e posizione vicina sul tratto rilevato: 100% della linea candidata entro 100 km, ma solo 57% della linea DWD. Mediana candidata→DWD circa 19 km; non è una precisione generale. |
| 12 UTC | Caldo scandinavo, in dominio intorno a 23° E | Il candidato caldo è più a est/sud; nessuna delle due linee è entro 100 km dell’altra nel confronto di questo caso. |
| 12 UTC | Occlusione orientale | Parziale sovrapposizione con linea classificata prevalentemente fredda: circa 24% DWD e 55% candidata entro 100 km. |
| 06/12 UTC | Sicilia senza fronte sinottico tracciato dal DWD | Coerente con l’assenza di geometrie candidate sulla Sicilia, solo per queste due ore. |

Nessun caso indipendente stazionario è validato da queste carte. Il
fronte stazionario che compare nel campione a +0 non può essere promosso a
risultato verificato. Il confronto non passa per intero il criterio
bidirezionale del benchmark esistente (≥60% in ciascun senso a 100 km);
la corrispondenza valida solo il segmento freddo atlantico vicino alle 12.
Non sono stati tarati parametri su queste due ore.

Una finestra da +0 a +9 tronca la storia delle tracce alle estremità;
i filtri di persistenza e di classificazione possono differire dal ciclo
operativo fino a +72. Anche due carte dello stesso sistema meteorologico
non sono due eventi indipendenti. Nessuna conclusione generale su errore,
POD/CSI, false allerte o bontà di occlusi/stazionari. L’indice di qualità del
motore non è una probabilità calibrata.

## Riprodurre il controllo del campione

Per ricostruire il campione quando il ciclo è disponibile su DWD:

```bash
PYTHONPATH=scripts python scripts/process_icon_eu_maps.py \
  --run 2026120406 --hours 9 --output /tmp/icon-eu-audit
```

Per estrarre le due collezioni incluse negli stessi file binari che legge
la mappa:

```python
import gzip, json, struct
from pathlib import Path

root = Path("/tmp/icon-eu-audit")
catalog = json.loads((root / "catalog.json").read_text())
for row in catalog:
    if row["leadHours"] not in (0, 6):
        continue
    raw = gzip.decompress((root / row["file"]).read_bytes())
    offset, length = struct.unpack_from("<II", raw, 14)
    fronts = json.loads(raw[offset:offset + length])["fronts"]
    assert fronts["properties"]["source"] == "ICON-EU"
    assert fronts["properties"]["validTime"] == row["validTime"]
    Path(f"/tmp/fronti-{row['leadHours']:02d}.geojson").write_text(json.dumps(fronts))
```

Il DWD archivia le carte sul catalogo operativo per un tempo limitato.
Per estendere la verifica conservare run, ore valide, sorgenti e GeoJSON,
preparare etichette da più giornate, includere esempi dei quattro tipi e
casi senza fronti, e usare il [benchmark indipendente](../benchmarks/fronts/README.md)
con tolleranze 50/75/100/150 km e un insieme di test congelato. I periodi con
dati mancanti non vanno contati come ore senza fronte.
