# Banca di casi storici per fronti occlusi

I casi sono stati scelti da un archivio estratto da carte al suolo DWD, **prima di leggere qualsiasi campo o output del modello**: tre per sviluppo e tre riservati in anni distinti. L'archivio di Stefan Niebler è [CC BY 4.0, Zenodo 5785817](https://doi.org/10.5281/zenodo.5785817), con [spiegazione dell’estrazione nel §2.1.3](https://doi.org/10.5194/wcd-3-113-2022). Le geometrie ripubblicate qui sono un sottoinsieme trasformato da [lat,lon] a [lon,lat], ritagliato geograficamente, con separazione dei salti oltre 180 km e segmenti residui sotto 100 km esclusi. La licenza riguarda il dataset derivato, non le immagini DWD: conserviamo solo il loro URL e l'hash.

`shortlist.py` verifica il checksum dell'archivio e produce `cases.json`. Per i positivi sceglie una lunga occlusione dentro i settori atlantico/continentale; per i controlli alpino-costieri sceglie un fronte freddo senza occlusioni estratte nella zona allargata. **Il controllo non implica assenza reale del fenomeno**: un'estrazione può omettere rami o confondere stazionari con fronti caldi/freddi. Il criterio privilegia fronti lunghi, dunque non è un campione rappresentativo di tutte le occlusioni.

I sei GIF originali DWD, recuperati via [archivio Wetter3](https://www.wetter3.de/archiv_dwd_dt.html), hanno tutti la data/ora corretta stampata in carta; `source-check.json` registra URL e SHA-256. Prima dello scoring vanno sovrapposti i singoli tracciati alla mappa originale con una proiezione verificata, e annotati tratti dubbi e copertura. Nessun sottotipo, direzione o stazionarietà è validato qui. Le date del test riservato non vanno usate per calibrare soglie, pesi o regole.

## Uso previsto

1. Sui soli casi di sviluppo, confrontare con campi orari ERA5 a parità di griglia un segnale di cresta 925–500 e una lingua calda/umida inclinata a 700/850; cercare un riscontro a bassa quota, separato dal segnale termico. Per le coordinate di pressione, escludere livelli sotto terreno.
2. Congelare il criterio e misurare hit, mancati e spuri per ciclone, con matching 100 km/60% reciproco e classificazione separata. Il test di Naud et al. ([DOI](https://doi.org/10.1002/qj.4491), 7 gennaio 2008) è un controllo fisico aggiuntivo, non un caso indipendente del nuovo benchmark.
3. ERA5 è una rianalisi più grossolana: prima di un rilascio, ripetere su cicli nativi ICON-EU contro carte DWD contemporanee, su altri sistemi, senza degradare caldi, freddi o stazionari.

Nessun campo ERA5 o modello è stato usato per scegliere queste date. Nessun risultato di accuratezza, calibrazione o rilascio è attribuibile alla selezione.
