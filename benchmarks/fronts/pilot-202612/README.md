# Pilota operativo ICON-EU: 3–4 dicembre 2026

Tre carte al suolo del Deutscher Wetterdienst, alle ore valide indicate
nei manifest. Assi tracciati a mano senza guardare le previsioni, da immagini
di lavoro larghe 1400 px. Proiezione polare adattata alla costa Natural
Earth (residuo indicativo mediano 1,2 px, p90 6,2 px). Le immagini non sono
ridistribuite. Ritaglio al rettangolo 20° O–45° E, 31–69° N e conservazione
dei soli frammenti di almeno 100 km. Il ritaglio è sul rettangolo, non
sull'impronta esatta del modello. Le etichette sono una singola lettura
approssimata di un'analisi al suolo, senza sottotipi delle occlusioni.

I GeoJSON `old` e `new` confrontano v22 e v23 sullo **stesso** input DWD
nativo. I cicli 3 dicembre 18 UTC e 4 dicembre 12 UTC sono stati eseguiti
con campo orario da +0 a +9 h. Si verificano +0 e +6 del primo ciclo,
+0 del secondo. Non è un benchmark del run operativo completo a +72.
Tre carte contigue condividono sistemi meteorologici; non costituiscono
un campione indipendente per tarare soglie stagionali o probabilità.
Le etichette e l'algoritmo di matching non sono cambiati tra le due prove.

```bash
for versione in old new; do
  python scripts/front_benchmark.py \
    benchmarks/fronts/pilot-202612/manifest-$versione.json \
    --split pilot --radius-km 100 --min-overlap 0.60 \
    --radius-grid-km 50,75,100,150
done
```

Entrambe le versioni hanno pubblicato 5 assi nelle tre ore verificate,
a fronte di 13 linee DWD tracciate. Il matching uno-a-uno con almeno il
60% di sovrapposizione in entrambe le direzioni ha dato 0 corrispondenze
a 50, 75 e 100 km e 1 a 150 km (freddo, tipo corretto). Le geometrie e
classi non cambiano fra le versioni in queste ore. Questo pilota non
dimostra un aumento di accuratezza sinottica. Il rilevamento dei tratti
analizzati dal DWD rimane in particolare il limite da affrontare.

## Sensibilità alla scala sinottica (solo offline)

A parità di input, ho provato anche 125 km e 170 km al posto di 150 km
nella localizzazione, applicando la stessa scala alla correzione verso
il bordo caldo. Il codice operativo non è stato cambiato da questa prova.

| Scala gaussiana | Linee emesse | Corrispondenze a 50 / 75 / 100 / 150 km |
|---|---:|---:|
| 125 km | 7 | 1 / 1 / 1 / 1 |
| 150 km | 5 | 0 / 0 / 0 / 1 |
| 170 km | 5 | 0 / 0 / 0 / 0 |

A 100 km, 125 km recupera il freddo atlantico del 4 dicembre alle 12 UTC
ma produce 6 assi senza riscontro,
contro 5 a 150 km. È un'ipotesi da ritestare su episodi non usati qui,
non un motivo per modificare l'intera soglia sinottica. I manifest
`manifest-scale-125.json` e `manifest-scale-170.json` riproducono il
confronto: si possono passare allo stesso comando di verifica.

Un controllo dei candidati prima del tracciamento mostra il collo di
bottiglia: il 3 dicembre alle 18 UTC, vicino alla linea dell'Europa
centrale, c'è un candidato con sovrapposizione 0,80 a 100 km, ma il
motore non trova conferme termiche e dinamiche sufficienti. Il 4 dicembre
alle 12 UTC, il candidato atlantico a 150 km è ammesso ma copre soltanto
una parte della linea (sovrapposizione bidirezionale 0,57 a 100 km);
la linea occlusa orientale ha riscontro solo parziale. Abbassare
indiscriminatamente il filtro di pubblicazione non risolve il secondo caso.
