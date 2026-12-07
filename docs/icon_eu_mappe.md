# Mappe ICON-EU (DWD)

La fonte è [DWD Open Data](https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p/),
griglia europea triangolare nativa (circa 6,5 km). Si rimappa al punto
nativo più vicino, entro 12 km, sulla griglia a 0,125° fra 20° O e 45° E,
31° e 69° N. Le coordinate CLAT/CLON devono avere UUID e dimensione
identiche ai campi DWD. La mappa deve indicare modello, run, risoluzione di
visualizzazione e scadenza. Nessun campo di ICON-2I viene usato come
sostituto implicito.

41 scadenze a intervalli di tre ore, da +0 a +120 h (5 giorni), per i
quattro cicli principali DWD (00/06/12/18 UTC). È l'orizzonte massimo di
[ICON-EU nel catalogo DWD](https://dwd.de/DWD/forschung/nwv/fepub/icon_database_main.pdf#page=103),
non di ICON globale. Il sito non sostituisce un ciclo principale con uno
dei cicli brevi (+51 h). Precipitazione in mm
sulle tre ore precedenti (assente a +0); vento a 10 m in m/s nel dato
trasportato, raffica nativa opzionale in km/h, temperatura a 2 m in °C,
PMSL in hPa, umidità ottenuta dal rapporto delle pressioni di saturazione a
T/TD, nuvolosità in percento, Z500 in metri geopotenziali. Per i livelli
925 e 850 hPa, pubblicati a 0,25°, dove la superficie di pressione è sotto il suolo nessun
valore è visualizzato. Theta-e e theta-w utilizzano le formule
termodinamiche del sito. ML-CAPE, zero termico DWD HZEROCL e limite neve DWD SNOWLMT
sono disponibili solo quando presenti nel feed. Il profilo verticale
facoltativo T/Z a 925, 850 e 700 hPa viene pubblicato a 0,5° con
maschera sul terreno; non usa un gradiente standard.
Non vengono generati probabilità, downscaling ICON-2I o indici temporaleschi
per analogia. Il passo a quota modellistica non è la risoluzione effettiva
della previsione.

Il catalogo JSON, gli step MSB1 e i file aggiuntivi gzip vengono pubblicati sul ramo
separato `icon-eu-data`; `gh-pages` continua a servire ICON-2I e il
frontend. Il sostituto entra in linea solo a elaborazione terminata e
non può sovrascrivere un ciclo più recente. Nello stesso ciclo, l'estensione
cambia URL per non confondere i client con cache e non sostituisce uno
snapshot con più fronti validati. Conserviamo massimo il ciclo
attuale e quello immediatamente precedente per le richieste di client
che hanno ancora in cache il vecchio catalogo. Il limite è 95 MB
compressi per ciclo, 2,5 MB per file. L'origine raw GitHub è pubblica;
una temporanea indisponibilità deve lasciare utilizzabile ICON-2I.

## Uso delle carte

Il selettore è nell'intestazione su desktop e in **Livelli → Modello di
previsione** su mobile. Si conserva l'ora di validità se il secondo modello
la pubblica, altrimenti si apre la scadenza più vicina e la barra indica l'ora
effettiva. La mappa ridisegna i confini del dominio. I campi non disponibili
si disattivano; in particolare non si riutilizzano indici temporaleschi,
probabilità di vicinato o climatologie di ICON-2I come se fossero ICON-EU.

Il rilievo cartografico è indipendente dai dati meteo. Per T a 2 metri si
può stimare l'effetto della quota usando la T nativa, l'orografia del
modello, un DEM e i livelli di temperatura effettivamente sopra il suolo.
Se non c'è supporto verticale, la mappa applica il lapse rate standard
(−6,5 °C/km) solo per scarti di quota non oltre 250 m; altrimenti resta
il dato del modello. Niente traslazione con il DEM per vento, raffica,
pioggia, nubi o umidità. Il DEM non rende la previsione valida al metro.


## Fronti sinottici

Le linee frontali sono pubblicate solo sulle carte ICON-EU. La previsione
europea e i suoi fronti appartengono allo stesso run DWD e alla stessa
ora di validità. Il tracking orario resta limitato a +78 h: oltre, il
feed nativo DWD pubblica i campi frontali necessari ogni tre ore.
Da +81 a +120 h la mappa è quindi disponibile senza analisi frontale
(questo non significa che non ci siano fronti). ICON-2I conserva i consueti campi in quota e la
diagnostica convettiva, senza miscelare le linee frontali di un altro
modello. Per metodo e limiti vedi [Analisi oggettiva dei fronti](algoritmo_fronti.md).
