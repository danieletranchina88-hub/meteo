'use strict';
// Gli strumenti da previsore: ore in Z e in ora italiana, carte pronte,
// scorciatoie da tastiera, link alla carta, estremi del campo in vista,
// punto di rugiada.
//
// Nessuno di questi aggiunge un dato: cambiano come si arriva a una carta e
// come la si legge. Le prove sorvegliano che restino fedeli a questa regola
// -- un'ora scritta in due fusi e' la stessa ora, un link riapre la stessa
// carta, gli estremi sono letti con la stessa funzione della scheda del
// punto.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '../..');
const html = fs.readFileSync(path.join(root, 'mappe.html'), 'utf8');
const meteogrammi = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
const stile = fs.readFileSync(path.join(root, 'modern-ui.css'), 'utf8');

function implementazione(nome, sorgente) {
  const testo = sorgente || html;
  const inizio = testo.indexOf('      function ' + nome + '(');
  assert.ok(inizio >= 0, 'manca ' + nome);
  return testo.slice(inizio, testo.indexOf('\n      }\n', inizio) + 8);
}

let ok = true;
function prova(nome, fn) {
  try { fn(); console.log('PASS ' + nome); }
  catch (errore) { ok = false; console.log('FALLITO ' + nome + ': ' + errore.message); }
}

function moduloOre(utc) {
  return new Function('let oraUtc = ' + utc + ';'
    + ['fusoAttivo', 'timelineFormatter', 'formatClockTime', 'formatDateTime', 'formatAltTime', 'formatRun', 'oreLeggibili']
      .map((n) => implementazione(n)).join('\n')
    + '\nreturn {formatClockTime, formatDateTime, formatAltTime, formatRun, oreLeggibili};')();
}

prova('la timeline riusa i formattatori senza confondere fuso o dettaglio', () => {
  const format = new Function(implementazione('timelineFormatter') + '\nreturn timelineFormatter;')();
  assert.equal(format('valid', 'UTC'), format('valid', 'UTC'));
  assert.notEqual(format('valid', 'UTC'), format('valid', 'Europe/Rome'));
  assert.notEqual(format('clock', 'UTC'), format('valid', 'UTC'));
});
prova('il run porta il suo nome in Z, in qualunque fuso', () => {
  for (const utc of [false, true]) {
    assert.equal(moduloOre(utc).formatRun({ runTime: '2026-11-09T12:00:00Z' }), 'Run 09 nov · 12Z');
    assert.equal(moduloOre(utc).formatRun({ runTime: '2026-01-05T00:00:00Z' }), 'Run 05 gen · 00Z');
  }
});

prova('la stessa ora si legge in ora italiana e in UTC', () => {
  const istante = new Date('2026-11-10T08:00:00Z');
  const locale = moduloOre(false), utc = moduloOre(true);
  // Novembre: ora solare, UTC+1.
  assert.match(locale.formatDateTime(istante), /mar 10 nov · 09:00$/);
  assert.equal(locale.formatAltTime(istante), '08Z');
  assert.match(utc.formatDateTime(istante), /mar 10 nov · 08:00 UTC$/);
  assert.equal(utc.formatAltTime(istante), '09:00 ora it.');
  // Luglio: ora legale, UTC+2. Il cambio di data a cavallo della mezzanotte
  // deve seguire il fuso scelto.
  const estate = new Date('2026-07-14T22:30:00Z');
  assert.match(locale.formatDateTime(estate), /mer 15 lug · 00:30$/);
  assert.equal(locale.formatAltTime(estate), '22:30Z');
  assert.match(utc.formatDateTime(estate), /mar 14 lug · 22:30 UTC$/);
});

prova('nel bollettino gli istanti ISO e i decimali diventano leggibili', () => {
  const testo = 'Nel periodo centrato su 2026-11-10T08:00:00Z il minimo e\' 1009.5 hPa a 48.04°N.';
  assert.equal(moduloOre(false).oreLeggibili(testo),
    'Nel periodo centrato su mar 10 nov 09:00 (08Z) il minimo e\' 1009,5 hPa a 48,04°N.');
  assert.match(moduloOre(true).oreLeggibili(testo), /mar 10 nov 08:00 UTC \(09:00 ora it\.\)/);
  // Un testo senza istanti non cambia, a parte i decimali.
  assert.equal(moduloOre(false).oreLeggibili('ICON-2I, 73 scadenze'), 'ICON-2I, 73 scadenze');
  assert.match(implementazione('appendBulletinParagraph'), /oreLeggibili\(text\)/,
    'il bollettino mostra ancora gli istanti ISO grezzi');
});

prova('il punto di rugiada segue la formula di Magnus', () => {
  const f = new Function(implementazione('dewPointCelsius') + '\nreturn dewPointCelsius;')();
  assert.ok(Math.abs(f(20, 50) - 9.26) < 0.05, 'Td(20 °C, 50 %) non e\' 9,3 °C');
  assert.ok(Math.abs(f(30, 70) - 23.9) < 0.1, 'Td(30 °C, 70 %) non e\' 23,9 °C');
  assert.ok(Math.abs(f(-5, 100) + 5) < 0.01, 'a saturazione la rugiada non coincide con la temperatura');
  assert.ok(f(15, 60) < 15, 'la rugiada supera la temperatura');
  assert.ok(Number.isNaN(f(NaN, 50)) && Number.isNaN(f(10, NaN)), 'un dato mancante produce un numero');
  assert.match(html, /id="detail-dewpoint"/, 'la scheda del punto non mostra la rugiada');
});

prova('le carte pronte usano solo campi che esistono', () => {
  const tabella = html.match(/const CARTE_PRONTE = \[[\s\S]*?\n      \];/);
  assert.ok(tabella, 'mancano le carte pronte');
  const carte = new Function(tabella[0] + '\nreturn CARTE_PRONTE;')();
  assert.equal(carte.length, 6, 'le carte pronte non sono piu\' sei: i tasti 1-6 non corrispondono');
  for (const carta of carte) {
    assert.ok(html.includes('data-layer="' + carta.campo + '"'), 'la carta ' + carta.id + ' usa un campo senza bottone');
    for (const chiave of ['isobare', 'fronti', 'isoipse']) {
      assert.equal(typeof carta[chiave], 'boolean', carta.id + ': manca ' + chiave);
    }
  }
  // Le particelle seguono il vento a 10 m: sulle carte in quota vanno spente.
  for (const id of ['850', '500']) {
    assert.equal(carte.find((c) => c.id === id).flusso, false, 'la carta ' + id + ' lascia le particelle a 10 m');
  }
  // La carta segnata e' quella che coincide con lo stato, non l'ultima premuta.
  const ctx = { weatherView: 'forecast', synopticChart: false, activeLayer: 'temp',
    showIsobars: true, showIsohypses: false, showFronts: true, CARTE_PRONTE: carte,
    frontiDisponibili: () => true };
  vm.createContext(ctx);
  vm.runInContext(implementazione('cartaAttiva'), ctx);
  assert.equal(ctx.cartaAttiva(), 'suolo');
  ctx.showFronts = false;
  assert.equal(ctx.cartaAttiva(), '', 'spenti i fronti a mano la carta Suolo resta segnata');
  ctx.activeLayer = 'geopot500'; ctx.showIsohypses = true;
  assert.equal(ctx.cartaAttiva(), '500');
  ctx.weatherView = 'satellite';
  assert.equal(ctx.cartaAttiva(), '');
});

prova('la tastiera non ruba i tasti a chi scrive e lascia Alt alla mappa', () => {
  const tasti = implementazione('tastoPrevisore');
  assert.match(tasti, /event\.ctrlKey \|\| event\.metaKey\) return;/, 'le scorciatoie rubano Ctrl/Cmd al browser');
  assert.match(tasti, /tag === "TEXTAREA" \|\| tag === "SELECT"/, 'le scorciatoie scattano nei campi di testo');
  assert.match(tasti, /if \(campoTesto\) return;/);
  assert.match(tasti, /if \(event\.altKey\) \{[\s\S]*?map\.panBy/, 'con Alt le frecce non spostano piu\' la mappa');
  assert.match(tasti, /if \(event\.shiftKey\) saltaOre\(freccia \* 6\);/, 'Maiusc + freccia non salta di sei ore');
  assert.match(tasti, /tag === "BUTTON" \|\| tag === "A" \|\| tag === "SUMMARY"\) return;/,
    'lo spazio su un bottone avvia anche l\'animazione');
  // Ogni tasto di campo punta a un campo vero.
  const campi = new Function(html.match(/const TASTI_CAMPO = \{[^}]+\};/)[0] + '\nreturn TASTI_CAMPO;')();
  for (const campo of Object.values(campi)) {
    assert.ok(html.includes('data-layer="' + campo + '"'), 'tasto verso un campo inesistente: ' + campo);
  }
  // La guida elenca i tasti che esistono davvero.
  for (const tasto of ['Maiusc', 'Spazio', 'Alt']) {
    assert.ok(html.includes('<kbd>' + tasto + '</kbd>'), 'la guida non spiega ' + tasto);
  }
});

prova('i salti contano ore vere, non posizioni', () => {
  const ore = Array.from({ length: 10 }, (_, i) => ({ validTime: new Date(Date.UTC(2026, 10, 10, i * 3)).toISOString() }));
  const visti = [];
  const ctx = { catalog: ore, ui: { slider: { value: '2' } }, Math, Number, Infinity,
    parseCatalogDate: (v) => new Date(v.validTime), vaiAllaScadenza: (i) => visti.push(i) };
  vm.createContext(ctx);
  vm.runInContext(implementazione('indicePerIstante') + implementazione('saltaOre'), ctx);
  // Passo di 3 ore: +6 ore sono due posizioni, non sei.
  ctx.saltaOre(6); ctx.saltaOre(-6);
  assert.deepEqual(visti, [4, 0]);
});

prova('il link riapre la stessa carta e non congela l\'ora di oggi', () => {
  const adesso = Date.UTC(2026, 10, 10, 8);
  const catalogo = Array.from({ length: 24 }, (_, i) => ({ validTime: new Date(adesso + (i - 4) * 3600000).toISOString().replace('.000Z', 'Z') }));
  const ctx = { URLSearchParams, String, Math, Number, Infinity, Date: { now: () => adesso },
    weatherView: 'forecast', activeModel: 'icon2i', activeLayer: 'temp', selectedLevel: 'surface', catalog: catalogo,
    currentIndex: 4, vistaMossa: false, selectedPoint: null,
    map: { getCenter: () => ({ lat: 41.512, lng: 12.987 }), getZoom: () => 6.44 },
    parseCatalogDate: (v) => new Date(v.validTime) };
  vm.createContext(ctx);
  vm.runInContext(implementazione('indicePerIstante') + implementazione('parametriLink'), ctx);
  assert.equal(ctx.parametriLink().toString(), '', 'sulla carta di partenza il link porta parametri inutili');
  ctx.currentIndex = 10; ctx.activeLayer = 'rain'; ctx.vistaMossa = true;
  ctx.selectedPoint = { lat: 41.9, lng: 12.49, title: 'Roma' };
  const p = ctx.parametriLink();
  assert.equal(p.get('campo'), 'rain');
  assert.equal(p.get('ora'), '2026-11-10T14Z');
  assert.equal(p.get('vista'), '41.51,12.99,6.4');
  assert.equal(p.get('lat'), '41.9000');
  assert.equal(p.get('nome'), 'Roma');
  ctx.activeModel = "iconeu"; ctx.frontLinkIndex = -1; ctx.showFronts = false;
  ctx.frontLinkIndex = -1; ctx.showFronts = false;
  assert.equal(ctx.parametriLink().get("modello"), "iconeu");
  assert.equal(ctx.parametriLink().has("fronti"), false);
  ctx.showFronts = true; ctx.frontsAvailable = () => true;
  assert.equal(ctx.parametriLink().get("fronti"), "1");
  ctx.frontsAvailable = () => false;
  assert.equal(ctx.parametriLink().has("fronti"), false, "non si condivide un prodotto non disponibile");
  // Il ripristino: un'ora che non e' piu' nel run non viene forzata.
  const ripristino = implementazione('ripristinaDaLink');
  assert.match(ripristino, /< 30 \* 60000/, 'un link vecchio viene forzato sulla scadenza piu\' vicina');
  assert.match(ripristino, /finally \{\s*linkRipristinato = true;/, 'dopo un link sbagliato l\'indirizzo non si aggiorna piu\'');
  assert.match(implementazione('programmaLink'), /if \(!linkRipristinato \|\| linkTimer\) return;/,
    'l\'indirizzo ricevuto viene riscritto prima di essere letto');
});

prova('gli estremi in vista si leggono come la scheda del punto', () => {
  const estremi = implementazione('estremiInVista');
  assert.match(estremi, /fieldValue\(activeLayer, punto\.gx, punto\.gy\)/,
    'gli estremi non usano la lettura della scheda del punto');
  assert.match(estremi, /info\.categorical\) return null/, 'estremi calcolati su un campo a classi');
  // Eseguito davvero: campo a gradiente lineare, estremi ai due bordi.
  const ctx = { Math, Number, Infinity, window: { innerWidth: 900, innerHeight: 600 },
    currentData: {}, activeLayer: 'temp', weatherView: 'forecast',
    map: { unproject: (p) => ({ lng: p[0], lat: p[1] }) },
    activeLayerInfo: () => ({ stops: [{ v: -40 }, { v: 40 }], decimals: 1 }),
    pointFromCoordinates: (lng, lat) => ({ gx: lng, gy: lat }),
    fieldValue: (_, gx) => gx / 900 * 30 };
  vm.createContext(ctx);
  vm.runInContext(implementazione('estremiInVista') + implementazione('posizioneLegenda')
    + 'const clamp = (v, a, b) => Math.max(a, Math.min(b, v));', ctx);
  const r = ctx.estremiInVista();
  assert.ok(r.minimo >= 0 && r.minimo < 1 && r.massimo > 29 && r.massimo <= 30, 'estremi sbagliati: ' + JSON.stringify(r));
  assert.equal(vm.runInContext('posizioneLegenda(0, activeLayerInfo())', ctx), 50);
  assert.equal(vm.runInContext('posizioneLegenda(99, activeLayerInfo())', ctx), 100);
  // Senza abbastanza punti validi non si scrive niente.
  ctx.pointFromCoordinates = () => null;
  assert.equal(ctx.estremiInVista(), null);
});

prova('le tacche della legenda non si accavallano', () => {
  const legenda = implementazione('updateLegend');
  assert.match(legenda, /const ingombro = 2\.2 \* String\(tick\)\.length \+ 1;/,
    'la distanza fra le tacche non segue la lunghezza del numero');
  assert.match(legenda, /programmaStatisticheVista\(\);/, 'cambiando campo gli estremi in vista non si aggiornano');
});

prova('i numeri si scrivono con la virgola', () => {
  const f = new Function(implementazione('formatValue') + '\nreturn formatValue;')();
  assert.equal(f(16.14, 1, '°C'), '16,1 °C');
  assert.equal(f(1016, 0, 'hPa'), '1016 hPa');
  assert.equal(f(42, 0, '/100'), '42/100');
  assert.equal(f(NaN, 1, '°C'), '--');
  assert.match(meteogrammi, /toFixed\(decimals\)\.replace\("\.", ","\)/, 'i meteogrammi scrivono ancora il punto decimale');
});

prova('i meteogrammi hanno icone disegnate e la notte vera', () => {
  const simboli = implementazione('weatherSymbol', meteogrammi);
  assert.doesNotMatch(simboli, /[☀-➿]|[\uD83C-\uD83E]/, 'tornano le emoji fra i simboli del tempo');
  const sole = new Function(implementazione('solarElevation', meteogrammi) + '\nreturn solarElevation;')();
  // Palermo: a mezzogiorno solare di novembre il sole e' a ~35 gradi, al
  // solstizio d'estate a ~75; alle 21 UTC e' notte fonda.
  assert.ok(Math.abs(sole(new Date('2026-11-10T11:10:00Z'), 38.1, 13.36) - 34.7) < 1.5);
  assert.ok(Math.abs(sole(new Date('2026-06-21T11:10:00Z'), 38.1, 13.36) - 75.3) < 1.5);
  assert.ok(sole(new Date('2026-11-10T21:00:00Z'), 38.1, 13.36) < -40);
});

prova('i nuovi comandi hanno il loro stile e non si duplicano', () => {
  for (const selettore of ['#carte-pronte', '#guida-tasti', '.ora-switch', '#legend-sonda', '#legend-vista']) {
    assert.ok(stile.includes(selettore), 'manca lo stile di ' + selettore);
  }
  for (const id of ['carte-pronte', 'guida-tasti', 'time-alt', 'legend-vista', 'legend-sonda']) {
    assert.equal(html.split('id="' + id + '"').length - 1, 1, 'id duplicato o mancante: ' + id);
  }
  assert.match(html, /collegaStrumentiPrevisore\(\);\s*\n\s*resizeCanvases\(\);/, 'gli strumenti non vengono collegati');
});

prova('il numero che scorre finisce sempre sul valore letto', () => {
  const scritti = [];
  let coda = [];
  let adesso = 0;
  const ctx = { Number, Math, prefersReducedMotion: false,
    performance: { now: () => adesso },
    requestAnimationFrame: (fn) => { coda.push(fn); return coda.length; },
    cancelAnimationFrame: () => { coda = []; } };
  vm.createContext(ctx);
  vm.runInContext('const numeroAnimato = { chiave: "", valore: NaN, frame: 0 };' + implementazione('animaNumero'), ctx);
  const el = { set textContent(v) { scritti.push(v); } };
  // Primo valore: scritto subito, senza animazione.
  ctx.animaNumero(el, 16.14, 1, 'temp|roma');
  assert.deepEqual(scritti, ['16,1']);
  // Stessa chiave, valore nuovo: scorre e termina esattamente sul nuovo.
  ctx.animaNumero(el, 19.56, 1, 'temp|roma');
  for (let giro = 0; giro < 40 && coda.length; giro += 1) { adesso += 20; const fn = coda.shift(); fn(adesso); }
  assert.equal(scritti[scritti.length - 1], '19,6');
  assert.ok(scritti.length > 3, 'il numero non scorre');
  // Chiave diversa (altro punto o altro campo): subito.
  const prima = scritti.length;
  ctx.animaNumero(el, 5, 0, 'wind|roma');
  assert.equal(scritti.length, prima + 1);
  assert.equal(scritti[scritti.length - 1], '5');
  // Animazioni ridotte: mai un valore intermedio.
  ctx.prefersReducedMotion = true;
  const prima2 = scritti.length;
  ctx.animaNumero(el, 9, 0, 'wind|roma');
  assert.equal(scritti.length, prima2 + 1);
  ctx.animaNumero(el, NaN, 0, 'wind|roma');
  assert.equal(scritti[scritti.length - 1], '--');
});

prova('l\'ingresso animato e\' una volta sola e rispetta le animazioni ridotte', () => {
  assert.match(html, /<body class="ingresso(?: [^"]*)?">/, 'manca la classe dell\'ingresso');
  assert.match(html, /document\.body\.classList\.remove\("ingresso"\)/, 'la classe dell\'ingresso non viene mai tolta');
  assert.match(html, /const conIngresso = !prefersReducedMotion && !richiesta\.has\("vista"\)/,
    'lo zoom d\'ingresso parte anche con le animazioni ridotte o su un link con inquadratura');
  // Tutte le animazioni dello strato estetico cadono sotto la regola globale.
  assert.match(stile, /@media \(prefers-reduced-motion: reduce\) \{\s*\*, \*::before, \*::after \{[^}]*animation: none !important;/,
    'le animazioni non si spengono piu\' con prefers-reduced-motion');
  // Lo strato estetico e' l'ultimo del file e ridefinisce i colori di base.
  const strato = stile.indexOf('ASPETTO PROFESSIONALE');
  assert.ok(strato > 0 && stile.indexOf('--accent-grad', strato) > strato, 'manca lo strato estetico');
  const meteo = fs.readFileSync(path.join(root, 'meteograms-ui.css'), 'utf8');
  assert.match(meteo, /TEMA SCURO, LO STESSO DELLA MAPPA/, 'i meteogrammi non hanno il tema della mappa');
  assert.match(meteo, /prefers-reduced-motion: reduce/, 'le animazioni dei meteogrammi ignorano le animazioni ridotte');
});

prova('piu\' mappa: un\'intestazione sola e pannelli a comparsa', () => {
  const js = fs.readFileSync(path.join(root, 'modern-ui.js'), 'utf8');
  // Sul computer ricerca, vista e carte entrano nell'intestazione.
  assert.match(js, /matchMedia\('\(min-width: 1100px\)'\)/, 'manca la soglia dell\'intestazione unica');
  assert.match(js, /centro\.append\(ricerca, vista, carteApri, carte\)/, 'ricerca, vista e carte non entrano nell\'intestazione');
  // Sotto la soglia tornano al loro posto: niente si duplica.
  assert.match(js, /segnaposto\.parentNode\.insertBefore\(ricerca, segnaposto\)/, 'la ricerca non torna al suo posto sotto i 1100 px');
  assert.match(js, /querySelector\('\.drawer-content'\)\.prepend\(carte\)/, 'le carte non tornano nel menu dei livelli');
  // Le carte si aprono a comparsa e si richiudono da sole.
  assert.match(js, /e\.key === 'Escape' && document\.body\.classList\.contains\('carte-aperte'\)/, 'Esc non chiude il menu delle carte');
  assert.match(stile, /body\.carte-aperte #testa-centro #carte-pronte \{ display: flex;/, 'il menu delle carte non compare');
  // La scheda del modello ripeteva il marchio: via.
  assert.match(stile, /html body \.model-context \{ display: none !important; \}/, 'la scheda del modello copre ancora la mappa');
  // Mentre la mappa si muove i pannelli si sfumano.
  assert.match(stile, /body\.mappa-in-moto #quick-layers, body\.mappa-in-moto #legend-card, body\.mappa-in-moto #readout-card/,
    'i pannelli non si fanno da parte mentre si muove la mappa');
  // Sul telefono la scheda del punto sta in basso e prende il posto della legenda.
  assert.match(stile, /body\.readout-open #legend-card, body\.readout-open #legend-card\.expanded/, 'sul telefono legenda e scheda si sovrappongono');
});

prova('le etichette dei giorni non si accavallano', () => {
  const giorni = [{ left: '0%' }, { left: '3%' }, { left: '36%' }, { left: '69%' }, { left: '100%' }];
  const bottoni = giorni.map((g) => ({ style: g, hidden: false }));
  const ctx = { parseFloat, Array, document: { getElementById: () => ({ clientWidth: 400, children: bottoni }) } };
  vm.createContext(ctx);
  vm.runInContext(implementazione('diradaGiorniTimeline'), ctx);
  ctx.diradaGiorniTimeline();
  // 3 % di 400 px sono 12 px: la prima etichetta si nasconde, le altre restano.
  assert.deepEqual(bottoni.map((b) => b.hidden), [true, false, false, false, false]);
});

prova('l\'anomalia a 850 hPa e\' un campo in quota vero', () => {
  assert.match(html, /data-layer="t850_anom"/, 'manca il bottone dell\'anomalia');
  assert.match(html, /t850_anom: \{\s*label: "Anomalia T a 850 hPa"[\s\S]*?upper: true/, 'l\'anomalia non e\' un campo in quota');
  assert.match(implementazione('selectedPressureLevel'), /key === "t850_anom"\) return "850"/, 'l\'anomalia non legge il livello 850');
  assert.match(implementazione('upperFieldArray'), /key === "t850_anom"\) return levelData\.tAnom/, 'l\'anomalia non legge il suo campo');
  // Senza la conversione, i punti mancanti (null) diventerebbero zeri: un'anomalia nulla inventata.
  assert.match(implementazione('compactUpperData'), /"thetaE", "tAnom"\]/, 'i punti mancanti dell\'anomalia diventano zero');
  // Scala simmetrica attorno allo zero.
  const ancore = new Function(html.match(/const T850_ANOM_ANCHORS = \[[\s\S]*?\n      \];/)[0] + '\nreturn T850_ANOM_ANCHORS;')();
  assert.equal(ancore[0].v, -ancore[ancore.length - 1].v, 'la scala dell\'anomalia non e\' simmetrica');
  assert.ok(ancore.some((a) => a.v === 0 && a.c.every((c) => c > 240)), 'lo zero non e\' bianco');
  // Un run che non porta ancora il campo lo dice e torna a T850.
  assert.match(implementazione('requestUpperData'), /activeLayer === "t850_anom" && !hasLayerData\("t850_anom"\)/,
    'senza il campo nel run la carta resta vuota senza spiegazione');
});

prova('le frecce della home seguono il flusso e il CSV mantiene la provenienza', () => {
  const html = meteogrammi;
  const read = (start, end) => {
    const offset = html.indexOf(start);
    const stop = html.indexOf(end, offset + start.length);
    assert(offset >= 0 && stop > offset, start);
    return html.slice(offset, stop);
  };
  const func = name => read('      function ' + name + '(', '\n      }') + '\n      }';
  const strip = {};
  const download = { click() {} };
  let blob;
  const document = {
    getElementById(id) { return id === 'download' ? download : strip; },
    createElement() { return download; }
  };
  const state = {
    manifest: { runTime: '2026-12-21T00:00:00Z' },
    latitude: 38.1157, longitude: 13.3615,
    series: { times: Array.from({ length: 19 }, (_, i) => ({
      validTime: new Date(Date.UTC(2026, 11, 21, i)).toISOString()
    })) }
  };
  const ctx = { document, state, Blob: class { constructor(parts) { this.parts = parts; } }, setTimeout() {}, URL: {
    createObjectURL(value) { blob = value; return 'blob:test'; }
  } };
  vm.createContext(ctx);
  vm.runInContext([
    ...['finite', 'format', 'escapeHtml', 'mapValues', 'windDirection', 'compass', 'renderDirection'].map(func),
    read('      const timeFormats', '      function runLabel'),
    read('      function windSpeed', '\n      function windDirection'),
    read('      const at = ', '\n'), read('      const $ = ', '\n'),
    read('      $("download").onclick', '      function updateNav')
  ].join('\n'), ctx);

  const u = [], v = [];
  const vectors = [[0,-5],[0,5],[5,0],[-5,0],[0,0],[null,5],[0,-0.01]];
  vectors.forEach(([a,b], i) => { u[i*3] = a; v[i*3] = b; });
  state.series.wind10 = ctx.windSpeed(u, v);
  state.series.direction10 = ctx.windDirection(u, v);
  const sample = values => Array.from(values).filter((_, i) => i % 3 === 0);
  assert.deepEqual(sample(state.series.direction10), [0,180,270,90,null,null,0]);
  assert.deepEqual(sample(state.series.wind10).slice(0,6), [18,18,18,18,0,null]);
  assert.deepEqual(sample(state.series.direction10).map(ctx.compass), ['N','S','O','E','—','—','N']);
  ctx.renderDirection(state.series.direction10, state.series.wind10);
  const cells = strip.innerHTML.split('<div class="direction-cell"').slice(1);
  assert.deepEqual(cells.map(cell => cell.match(/rotate\((\d+)deg\)/)?.[1] ?? null),
    ['180','0','90','270',null,null,'180']);
  assert.match(cells[0], /aria-label="[^"]*Da N, verso S"/);
  assert.match(cells[4], /Calma di vento"[^>]*>—<\/span>/);
  assert.match(cells[5], /Direzione non disponibile"[^>]*>—<\/span>/);
  assert.match(html, /Le frecce seguono il flusso; tabella e CSV indicano la provenienza\./);
  download.onclick();
  const [header, ...rows] = blob.parts.join('').replace(/^\uFEFF/, '').split('\r\n').map(line => line.split(';'));
  const d = header.indexOf('Direzione di provenienza °');
  const w = header.indexOf('Vento km/h');
  assert.deepEqual(sample(rows).map(row => row[d]), ['0,00','180,00','270,00','90,00','','','0,00']);
  assert.deepEqual(sample(rows).map(row => row[w]), ['18,00','18,00','18,00','18,00','0,00','','0,04']);
});

console.log(ok ? 'ESITO: SUPERATO' : 'ESITO: DA RIVEDERE');
process.exitCode = ok ? 0 : 1;
