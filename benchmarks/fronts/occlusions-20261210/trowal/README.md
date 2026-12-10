# Occlusioni ICON-EU: prova tridimensionale della cresta termica

**Stato: sperimentale, nessuna modifica in produzione.** Il codice riconosce candidati in quota e li confronta a posteriori con analisi al suolo: non è un classificatore operativo e non modifica il metodo della tripla giunzione.

## Fisica e traduzione nel codice

- [Schultz e Vaughan (2011)](https://doi.org/10.1175/2010BAMS3057.1): la lingua calda si avvolge attorno al minimo per rotazione differenziale e deformazione; una tripla giunzione ben visibile è utile, non necessaria in ogni fase matura. Una linea fredda che curva da sola non è prova di occlusione.
- [Naud e colleghi (2023), §2](https://doi.org/10.1002/qj.4491): la cresta dello spessore 1000–500 hPa è un indicatore bidimensionale del settore occluso in quota (TROWAL), non una linea di superficie. Calcoliamo F = |∇Φ| div(∇Φ/|∇Φ|), dalla curvatura del campo perpendicolare al gradiente. Testiamo lo spessore 1000–500 e 925–500 da geopotenziali reali ICON-EU, mascherando i livelli sotto suolo o entro 5 hPa dalla superficie. Nessuna soglia del metodo climatologico viene importata: il quinto percentile e la scala di levigatura sono parametri esplorativi, non prescrizioni DWD.
- `otr.py` prova una conferma 700/850 hPa: due gradienti di θe opposti sui fianchi della cresta alta, con massimo termico inferiore ammesso disassato. Una sequenza di casi sintetici verifica che passino una lingua calda inclinata, ma non una pendenza monotona, un fronte freddo a singolo gradiente, una valle termica, dati mancanti o assenza di minimi.
- `axis.py` collega alla cieca le creste 925–500 entro 650 km da bassi centri, con lunghezza minima 200 km. `corroborate.py` prova vorticità ciclonica a 925 hPa e omega a 700 hPa come segnali aggiuntivi. La carta non entra in rilevamento, tracciamento o filtro: solo nel punteggio. Il valore della vorticità è una derivata locale piana su griglia lat/lon, non un diagnostico esatto sferico.
- [Stoelinga, Locatelli e Hobbs (2002)](https://journals.ametsoc.org/view/journals/bams/83/5/1520-0477_2002_083_0709_wocoaf_2_3_co_2.xml): per distinguere occlusione calda o fredda, la pendenza va valutata rispetto al lato più stabile, non semplicemente a quello più freddo. Il prototipo non attribuisce sottotipo o direzione. La classe nel file di scoring indica l'ipotesi da verificare, non una conferma fisica.

## Risultati

| ICON-EU 10 dicembre 00 UTC | Candidati di cresta 925–500 | Corrispondenze con criterio 100 km e 60% reciproco | Senza riscontro |
|---|---:|---|---:|
| +0, carta delle 00 UTC | 10 | Nessuna | 10 |
| +6, carta delle 06 UTC | 6 | 1 tratto occluso tra Groenlandia e Atlantico, 61,4%; 1 su 4 tratti occlusi di riferimento | 5 |
| Totale con filtro vorticità + ascesa | 8 | Nessuna: il filtro elimina anche il tratto corrispondente | 8 |

Il settore 925–500 è visibile su circa l'85% della griglia, contro il 36–40% per 1000–500 con maschera fisica, che perde entrambe le parti norvegesi. Le percentuali di prossimità tra punti e maschera non sono corrispondenze di linee. Il segnale puntuale 700/850 non ricostruisce nessun asse del caso iniziale del 9 dicembre e intercetta anche un ramo caldo nel caso del 10. Gli orari dello stesso ciclone non sono repliche indipendenti. **Non introdurre nuove linee sul sito.**

La prossima prova è accoppiare la cresta in quota a un asse più basso seguendone pendenza e persistenza da un'ora all'altra, senza imporre che l'ascesa le coincida esattamente. Prima di pubblicare: geometria al suolo verificata più volte su cicloni diversi, controllo esplicito di fronti freddi curvi e dei falsi positivi, sottotipi incerti lasciati tali.

## Riproduzione

Dalla directory di questo report, con `PYTHONPATH` che include `scripts` del repo e con le dipendenze del progetto:

```sh
python recent.py                   # solo 12 campi × 2 scadenze + coordinate DWD
python axis.py
python corroborate.py
REPLAY_DIR=/path/to/local/replays python otr.py  # opzionale: pickle prodotti in locale
```

Per ripetere solo i controlli sintetici: `python -c 'from otr import unit; unit()'`. Usa esclusivamente pickle che hai generato con il [collector del benchmark precedente](https://github.com/danieletranchina88-hub/meteo/blob/meteo/calibrazione-fronti-20261208/benchmarks/fronts/calibration-20261208/collect.py). Non scaricare né eseguire pickle di terzi. Gli input DWD pubblici possono ruotare; i risultati numerici sono inclusi. Riferimenti: [9 dicembre 00 UTC](https://opendata.dwd.de/weather/charts/analysis/Z__C_EDZW_20261209014639_tka01%2Cana_bwkman_dwdna_O_000000_000000_202612090000_WV12SW.png), [10 dicembre 00 UTC](https://opendata.dwd.de/weather/charts/analysis/Z__C_EDZW_20261210025928_tka01%2Cana_bwkman_dwdna_O_000000_000000_202612100000_WV12SW.png) e [10 dicembre 06 UTC](https://opendata.dwd.de/weather/charts/analysis/Z__C_EDZW_20261210075041_tka01%2Cana_bwkman_dwdna_O_000000_000000_202612100600_WV12SW.png). Assi manuali congelati prima di questa prova; incertezza della digitazione circa 25–30 km.
