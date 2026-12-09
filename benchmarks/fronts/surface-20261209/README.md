# Prova offline: posizione dei fronti caldi in coordinate di pressione

Esperimento isolato: non è importato dal motore operativo, non cambia il sito,
non genera dati in produzione e non è una stima della quota geometrica.
Confronta la stessa previsione con e senza una variante di posizionamento;
i filtri di rilevamento, il tracking e i tipi non vengono cambiati.

## Metodo

Conserva l'asse originale a 850 hPa, la linea attuale spostata verso l'aria
calda e la proiezione di prova. Cerca massimi locali di gradiente direzionale
di θw a 850 e 925 hPa, separati in modo compatibile con un fronte caldo.
Stima lo spostamento verso la superficie in log-pressione; richiede pressione
vera sufficiente perché entrambi i livelli siano sopra il terreno. A sostegno
richiede un minimo relativo di pressione al livello del mare e convergenza di
vento a 10 m in un profilo trasversale. Se la coerenza non copre il 60% della
linea, non sostituisce il normale spostamento. Non applica due offset, non
muove altri tipi e protegge le giunzioni e il bordo del dominio.

Controlli sintetici: caso caldo coerente; rigetto con pendenza opposta, 925
sotto terra, pressione piatta, vento divergente, salto orografico/costiero,
terreno alto o vento mancante. Non sono una validazione su episodi reali
di costa/montagna. Soglie fissate prima del replay, non ottimizzate sui risultati.

Assi manuali DWD salvati in `labels.json` prima di aprire le geometrie.
Validità: [8 dicembre 18 UTC](https://opendata.dwd.de/weather/charts/analysis/Z__C_EDZW_20261208201401_tka01%2Cana_bwkman_dwdna_O_000000_000000_202612081800_WV12SW.png),
[9 dicembre 00 UTC](https://opendata.dwd.de/weather/charts/analysis/Z__C_EDZW_20261209014639_tka01%2Cana_bwkman_dwdna_O_000000_000000_202612090000_WV12SW.png),
[06 UTC](https://opendata.dwd.de/weather/charts/analysis/Z__C_EDZW_20261209092404_tka01%2Cana_bwkman_dwdna_O_000000_000000_202612090600_WV12SW.png) e
[12 UTC](https://opendata.dwd.de/weather/charts/analysis/Z__C_EDZW_20261209150246_tka01%2Cana_bwkman_dwdna_O_000000_000000_202612091200_WV12SW.png).
I rami caldi Atlantico e Mare del Nord appartengono a sistemi diversi; più
ore dello stesso sistema non sono prove indipendenti. Il caso atlantico
è stato individuato nel monitoraggio prima di questo replay: è utile per
diagnosticare, non costituisce da solo una conferma indipendente.

Matching invariato: uno-a-uno, almeno 60% di ognuna delle due linee entro
100 km. Assi ritagliati alla copertura effettiva DWD; incertezza della
digitalizzazione di circa 25–30 km. I replay usano finestre di tracking
più brevi della produzione: il confronto è fra bracci a input identici.

## Riproduzione

Dalla radice del repository:

```sh
PYTHONPATH=scripts python benchmarks/fronts/surface-20261209/test_experiment.py
PYTHONPATH=scripts python benchmarks/fronts/surface-20261209/score_saved.py
```

Per ripetere da GRIB, se ancora disponibili, usare il `collect.py` del
benchmark dell'8 dicembre con `2026120818 9` e `2026120900 12`. Eseguire
`experiment.py` con i tre argomenti: cache pickle locale, `labels.json`,
output JSON. Non caricare cache pickle fornite da terzi.

## Risultato: nessuna modifica da pubblicare

Due cicli, 23 ore native complessive senza campi mancanti, cinque scadenze
valutate e nessun errore di rilevamento. A criterio congelato: **0 su 37
riferimenti, 19 previsioni non abbinate, prima e dopo**. Nessuna linea è
stata spostata. Le due linee interamente calde associate a un asse originale
non hanno alcun vertice che soddisfa insieme i controlli; già i massimi
coerenti 850/925 non hanno supporto secondo i criteri fissati. Altre tre
linee di tipo prevalente caldo sono in realtà composte da freddo e caldo;
non si può spostare tutta la traccia senza alterare anche il tratto freddo.
Il candidato caldo del Mare del Nord a 00 UTC (replay 8 dicembre 18 UTC +6)
raggiunge il 59,32% tra i candidati che passano i controlli, ma il suo miglior
riscontro nelle geometrie finali è 0%: ciò indica un problema anche dopo il
rilevamento, non risolvibile spostando solo la linea già pubblicata.

**Controllo diagnostico separato**, senza cambiare il criterio principale:
se si valutano i tratti di tipo distinti nella stessa geometria (minimo
100 km), emerge lo stesso fronte freddo baltico sulla carta delle 00 UTC
in due inizializzazioni, con tipo corretto e sovrapposizione 85,56% e
82,72%. Non sono due eventi, né un miglioramento del prototipo. Il tratto
caldo atlantico del 9 dicembre 12 UTC rimane sotto soglia: 45,95% considerando
solo il suo segmento caldo (48,65% su tutta la linea). Perciò il prossimo
bersaglio utile è seguire e valutare singolarmente i tratti caldi e freddi
delle tracce miste, tenendo fisse le giunzioni; non basta cambiare l'offset
o allargare la tolleranza.

Gli archivi contengono le linee baseline e trial, gli assi fisici associati,
la diagnostica dei candidati respinti e il test separato sui sottotipi;
quest'ultimo si riproduce con `segment_diagnostic.py` sui JSON decompressi.
Il controllo fisico per asse si ripete con `diagnose.py` e la stessa cache.
