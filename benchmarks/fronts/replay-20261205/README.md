# Fronti ICON-EU: prova di direzione e localizzazione del 5 dicembre 2026

**Stato: offline, non distribuito.** Stesso ciclo DWD ICON-EU delle 06 UTC, dieci ingressi orari da +0 a +9 h, confronto a +0 e +6. La baseline (v23) e la variante di direzione usano la stessa localizzazione a 150 km; la variante a 125 km cambia solo la scala del rilevatore principale e il corrispondente riferimento di larghezza per il bordo caldo. A/B sulla medesima griglia 0,125°, senza cambiare dati di produzione.

## Riferimenti e criterio

- [Hewson, *Objective fronts*](https://doi.org/10.1017/S1350482798000553): distinguere la zona baroclina dalla linea tracciata sul suo lato caldo.
- [ECMWF, guida al prodotto frontale](https://confluence.ecmwf.int/pages/viewpage.action?pageId=266572520): gradiente di temperatura potenziale di bulbo umido e avvezione per il tipo; una superficie isobarica più alta può spostare l'asse rispetto alla carta al suolo.
- [Schemm et al., confronto di metodi](https://doi.org/10.1002/qj.2471) e [Thomas e Schultz, scelta del campo](https://doi.org/10.1175/BAMS-D-18-0137.1): la sola rotazione del vento può perdere fronti caldi; la carta di un analista resta un riferimento interpretato, non una verità puntuale.
- [Schultz e Mass, occlusioni](https://journals.ametsoc.org/view/journals/bams/83/5/1520-0477_2002_083_0709_wocoaf_2_3_co_2.xml) e [Schultz e Vaughan, revisione dell'occlusione](https://doi.org/10.1175/2010BAMS3057.1): avvezione, incrocio di tratti o temperatura al suolo non bastano a definire il sottotipo; servono struttura, stabilità e contesto.

Assi DWD al suolo delle 06 e 12 UTC tracciati separatamente, prima di vedere le previsioni. Le sorgenti precise sono in `assi.json`. Proiezione polare adattata alla costa su anteprima da 1.400 pixel: residuo indicativo mediano 0,7 px e p90 4,1 px, non precisione certificata. Ritaglio all'effettiva copertura DWD usata dall'adattatore; frammenti di riferimento sotto 100 km esclusi. Le immagini DWD non sono ripubblicate.

| Configurazione | Assi previsti | Assi di riferimento | Match a 50 / 75 / 100 / 150 km | Tipo giusto a 100 km |
|---|---:|---:|---:|---:|
| v23, 150 km | 8 | 5 | 0 / 1 / 2 / 2 | 2 su 2 |
| Solo direzione trasversale, 150 km | 8 | 5 | 0 / 1 / 2 / 2 | 2 su 2 |
| Localizzatore a 125 km | 8 | 5 | 0 / 1 / 2 / 2 | 2 su 2 |

Matching uno-a-uno con almeno il 60% di sovrapposizione in entrambe le direzioni. I due match sono lo stesso **fronte freddo atlantico-norvegese**, a ore diverse: copertura DWD entro 100 km del 93% e 83% nella baseline. Nessuna corrispondenza completa ai tre tratti caldi. Il test a 125 km non migliora il conteggio e non è proposto per la produzione. Nessuna classe stazionaria o occlusa con riferimento valutabile in questo campione. Queste due carte non rappresentano episodi indipendenti; è un controllo separato dal pilota del 3–4 dicembre, non una validazione stagionale.

## Correzione in prova: direzione, non rilevamento

Prima: azimut dal centro della polilinea. Se un tratto prende o perde un ramo, il centro può spostarsi anche quando il tratto comune resta quasi fermo. Esempio dal ciclo operativo +27→+30 h: traccia 6, circa 3.219→1.386 km di lunghezza, movimento apparente del centro 248 km/h; l'86% del tratto corto cade entro 100 km dal lungo. Il numero del centro **non** è la velocità del fronte.

Proposta: campionamento lungo l'arco corto, punto più vicino sull'altro segmento, proiezione sulle normali fisiche di θw. Restituisce una direzione solo se esiste supporto lungo l'asse, il moto trasversale ha un azimut coerente e il segno del moto geometrico non contraddice il consenso. Nessuna modifica a rilevamento, tipo, velocità di consenso o sottotipo. Nel replay: geometrie, tipi e velocità identici su tutte le 16 feature / 4 scadenze. A +0 il fronte freddo passa da 106° a 119°; dal confronto geometrico indicativo dei due assi DWD tra le 06 e le 12 risulta ~117°. Non è una misura indipendente della velocità e non basta per approvare una distribuzione. Dieci suite frontali eseguite, compresi casi sintetici di allungamento, moto trasversale, vertici invertiti e segnali in conflitto.

## Rifare il punteggio sulle geometrie conservate

```bash
PYTHONPATH=scripts python - <<'PY'
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from front_benchmark import evaluate_case, load_fronts
data = json.loads(Path('benchmarks/fronts/replay-20261205/assi.json').read_text())
with TemporaryDirectory() as tmp:
    path = Path(tmp) / 'axes.geojson'
    def read(collection):
        path.write_text(json.dumps(collection))
        return load_fronts(path)
    for name in ('base', 'heading', '125-valid'):
        scores = [0, 0, 0, 0]
        for case in data['axes'].values():
            predictions, labels = map(read, (case[name], case['label']))
            for i, radius in enumerate((50, 75, 100, 150)):
                scores[i] += evaluate_case(predictions, labels, radius, .60)['truePositives']
        print(name, scores)
PY
```

Per promuovere una modifica: ripetere su cicli completi e sistemi diversi, stabilire prima la tolleranza, includere coste e rilievi senza fronti, separare posizione, copertura, falsi positivi, tipo e direzione. Non aumentare semplicemente le soglie o il peso del vento per far entrare più linee. Per il ramo caldo provare supporto verticale e fase di θw sopra il suolo, senza rendere la rotazione del vento un requisito assoluto; misurare anche le false linee che l'esperimento introduce.
