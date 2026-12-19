# Sicilia Meteo

[Sito](https://danieletranchina88-hub.github.io/meteo/) · [Atlante delle previsioni](https://danieletranchina88-hub.github.io/meteo/mappe.html) · [Meteogrammi](https://danieletranchina88-hub.github.io/meteo/meteograms.html) · [Radar e satellite](https://danieletranchina88-hub.github.io/meteo/radar.html)

Mappe meteorologiche per la Sicilia e l’Europa. Nell’Atlante si possono cambiare modello, variabile e ora di validità; legenda e unità si aggiornano con il livello selezionato.

## Modelli disponibili

| Modello | Uso nell’Atlante | Cicli pubblicati (UTC) | Scadenze |
| --- | --- | --- | --- |
| **ICON-2I** | Dettaglio locale, con particolare attenzione all’Italia e alla Sicilia | 00 e 12 | 73, ogni ora da +0 a +72 h |
| **ICON-EU** | Quadro europeo e diagnosi dei fronti sinottici | 00, 06, 12 e 18 | 41, ogni 3 ore da +0 a +120 h |

Gli orari dei cicli indicano l’inizializzazione del modello, non l’ora in cui i file diventano disponibili. Su desktop il modello si cambia nell’intestazione; su mobile in **Livelli → Modello di previsione**. Per risoluzione e copertura delle mappe europee vedi [i dettagli di ICON-EU](docs/icon_eu_mappe.md).

## Come leggere la mappa

- **Temperatura:** aria a 2 m, in °C. La legenda separa il sottozero dalle temperature positive. Il rilievo cartografico non implica risoluzione meteorologica al metro.
- **Vento e raffiche:** vento a 10 m; le raffiche sono una variabile distinta, dove disponibile. Segui unità e soglie della legenda.
- **Precipitazioni:** accumulo in **mm**, non intensità in mm/h. La pioggia va dal turchese al bordeaux; il viola identifica la neve, in **mm d’acqua equivalente**, non in centimetri di neve al suolo. Il velo grigio rappresenta le nubi, non la precipitazione. Per ICON-EU l’accumulo riguarda le tre ore precedenti l’ora di validità; il campo è assente a +0 h.

## Fronti sinottici

Le linee frontali sono una diagnosi automatica calcolata **solo su ICON-EU**, con i dati [DWD Open Data](https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p/). Sono pubblicate fino a **+78 h**; da +81 a +120 h sono disponibili i campi meteo ma non l’analisi frontale. Un livello assente non significa che non ci siano fronti. ICON-2I non usa linee frontali di altri modelli.

Vedi [metodo e limiti dell’analisi oggettiva dei fronti](docs/algoritmo_fronti.md).

## Contributi

Per segnalare un problema, indica pagina, modello, ciclo e ora di validità. Se riguarda la mappa, aggiungi il livello e, se possibile, il collegamento alla vista.
