# Calibrazione offline ICON-EU: 8 dicembre 2026

**Esito: nessuna variante da pubblicare.** Il ramo contiene solo codice e dati del benchmark, non modifiche alla previsione.

## Protocollo congelato

Ciclo DWD 2026120800, ore native +0…+18, campi e griglia identici tra gruppi. Le due analisi DWD al suolo ([06 UTC](https://opendata.dwd.de/weather/charts/analysis/Z__C_EDZW_20261208084500_tka01%2Cana_bwkman_dwdna_O_000000_000000_202612080600_WV12SW.png), [12 UTC](https://opendata.dwd.de/weather/charts/analysis/Z__C_EDZW_20261208145146_tka01%2Cana_bwkman_dwdna_O_000000_000000_202612081200_WV12SW.png)) erano state tracciate prima del primo confronto e ritagliate alla copertura effettiva. Immagini non ripubblicate. Una previsione può corrispondere a una sola linea DWD: almeno il 60% di ognuna delle due linee deve cadere entro 100 km dall'altra. Il tipo viene valutato dopo la corrispondenza spaziale. Non è un campione indipendente per approvare una modifica: è la taratura sul caso dell’8 dicembre. In entrambe le analisi manca una classe stazionaria etichettata.

| Configurazione | Riscontri geometrici / 11 | Previsioni senza corrispondenza | Tipi corretti |
| --- | ---: | ---: | ---: |
| Attuale, sigma 150 km | 1 | 7 su 8 | 0 su 1 |
| Sigma 100 km | 1 | 7 su 8 | 0 su 1 |
| Sigma 200 km | 0 | 8 su 8 | — |
| Candidati aggiuntivi a 925 hPa, stessi controlli a 850 hPa | 0 | 8 su 8 | — |

Il candidato a 925 hPa non scavalca i controlli termici/dinamici esistenti e non aggiunge una seconda linea dove c'è già sovrapposizione con un asse a 850 hPa. Sul caso caldo del Mare del Nord migliora il miglior riscontro **prima dei filtri** dal 37% al 46%, insufficiente per localizzare il fronte. Il filtro che scarta entrambe le linee è `thermal-core`. Abbassare il filtro non correggerebbe la posizione. La baseline con il ciclo 12 UTC sulla stessa carta delle 12 conferma l'assenza di riscontri (0 su 4), con una finestra di tracciamento diversa (+0…+6): sensibilità, non prova indipendente né attribuzione causale alla scadenza.

La corrispondenza sul Baltico (74% di sovrapposizione minima) è un'occlusione DWD classificata fredda. Nella stessa scadenza l'unico fronte caldo pubblicabile è a circa 506 km da quel tratto freddo, quindi allargare la tolleranza della tripla giunzione da 70 km introdurrebbe un collegamento non giustificato. Il ramo caldo va prima localizzato. Non è stato testato un nuovo sottotipo d’occlusione.

Prossima ipotesi, non convalidata: stimare la proiezione verso il basso del fronte caldo con la coerenza del gradiente di temperatura potenziale di bulbo umido fra 850 e 925 hPa, accettarla solo sopra terreno con copertura valida e verificare la compatibilità con pressione e vento vicino al suolo. Provarla fuori campione contro un altro sistema, con aree di controllo costiere e montuose. Il confronto a quote diverse non va interpretato come errore puntuale dell'analista, cfr. [Thomas e Schultz](https://journals.ametsoc.org/view/journals/bams/100/5/bams-d-18-0137.1.xml).

## Riproduzione

Dalla radice del repository, il punteggio dei risultati salvati si verifica senza scaricare il modello:

```sh
PYTHONPATH=scripts python benchmarks/fronts/calibration-20261208/score_saved.py
```

Per ripetere il replay quando i GRIB sono ancora disponibili, copiare `collect.py`, `experiment.py` e `labels.json` in una cartella temporanea, puntare `PYTHONPATH` a `scripts` del commit `a490f974b66b17c9746ee919effa431274524f57` e usare le dipendenze del workflow ICON-EU. `collect.py` scrive una cache pickle locale: non usare cache ricevute da altri. Il replay non scrive su GitHub.

```sh
python collect.py 2026120800 18
for mode in baseline 100 200 vertical; do
  python experiment.py 2026120800 "$mode" 18
done
python collect.py 2026120812 6
python experiment.py 2026120812 baseline 6
```
