# Prova offline: persistenza oraria della cresta di spessore

Caso di **taratura già visto**, non holdout: ICON-EU del 10 dicembre 2026, 00 UTC. Il ciclo nativo è disponibile dal DWD; non risulta pubblicato sul sito. Ripresa senza cambiamenti la traccia candidata 925–500 hPa di `axis.py`. Unica modifica: tenere una linea solo se ha corrispondenze uno-a-uno con almeno il 60% di sovrapposizione reciproca entro 100 km per tre ore consecutive. A +0 si usano +0/+1/+2 (prova retrospettiva); a +6, +5/+6/+7. Non si sposta nessuna linea né si cambia la classificazione.

Le carte DWD 00 e 06 UTC, già congelate con copertura fissa, entrano solo nello scoring finale. La persistenza delle linee è determinata senza consultare le carte.

| Validità | Corrispondenze prima → dopo | Linee senza riscontro prima → dopo |
|---|---:|---:|
| 00 UTC | 0/8 → 0/8 | 10 → 7 |
| 06 UTC | 1/6 → 1/6 | 5 → 5 |

A 06 UTC la linea Groenlandia–Atlantico resta al 61,4%, ma tutte le cinque linee senza riscontro persistono anch'esse. **La persistenza, da sola, non distingue le strutture frontali**. Non pubblicare. Una prossima prova va eseguita su cicloni distinti e deve verificare la coerenza di una cresta in quota con un segnale al suolo, senza richiedere la collocazione esatta sul massimo di ascesa.

Riproduzione dalla radice del repo, con le dipendenze ICON-EU:
```sh
PYTHONPATH=scripts:benchmarks/fronts/occlusions-20261210/trowal python benchmarks/fronts/occlusions-20261210/trowal/persistence/run.py
```
Lo script legge solo quattro campi DWD per ora (PS, PMSL, FI925, FI500) e le coordinate native, usando i file NPZ locali di `recent.py` a +0/+6 se esistono. È riproducibile con GRIB ufficiali finché il DWD conserva il ciclo. Genera `frozen.json` e `result.json`; solo i punteggi compatti sono conservati nel ramo.
