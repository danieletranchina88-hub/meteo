'use strict';
// Le scelte del laboratorio delle mappe (08/11/2026): carta scura, vento a
// scie colorate, neve distinta dalla pioggia, temporali che pulsano con i
// lampi, valori sulle citta', sonda sotto il puntatore, isobare con A e B
// accese, dissolvenza fra le ore.
//
// Queste prove sorvegliano le regole che rendono onesti gli effetti: la neve
// e' decisa dal bulbo umido, un lampo compare solo dove il modello ha il
// segnale convettivo, la dissolvenza non inventa ore intermedie.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const html = fs.readFileSync(path.resolve(__dirname, '../../mappe.html'), 'utf8');

function implementazione(nome) {
  const inizio = html.indexOf('      function ' + nome + '(');
  assert.ok(inizio >= 0, 'manca ' + nome);
  return html.slice(inizio, html.indexOf('\n      }\n', inizio) + 8);
}
function tabella(nome) {
  const trovata = html.match(new RegExp('const ' + nome + ' = \\[[\\s\\S]*?\\n      \\];'));
  assert.ok(trovata, 'manca la tabella ' + nome);
  return trovata[0];
}
function costante(nome) {
  const trovata = html.match(new RegExp('const ' + nome + ' = [^;]+;'));
  assert.ok(trovata, 'manca ' + nome);
  return trovata[0];
}

let ok = true;
function prova(nome, fn) {
  try { fn(); console.log('PASS ' + nome); }
  catch (errore) { ok = false; console.log('FALLITO ' + nome + ': ' + errore.message); }
}

prova('la carta e\' scura ma non nera', () => {
  const luce = function (hex) {
    const n = parseInt(hex.slice(1), 16);
    return 0.2126 * (n >> 16) + 0.7152 * ((n >> 8) & 255) + 0.0722 * (n & 255);
  };
  const terra = html.match(/const MAP_LAND = "(#[0-9a-f]{6})";/)[1];
  const mare = html.match(/const MAP_SEA = "(#[0-9a-f]{6})";/)[1];
  assert.ok(luce(terra) < 78 && luce(mare) < 60, 'la carta non e\' scura');
  assert.ok(luce(terra) > 8 && luce(mare) > 8, 'la carta e\' nera');
  assert.ok(luce(terra) > luce(mare) + 16, 'terra e mare non si distinguono');
  // Sulla carta scura i nomi sono chiari con alone scuro, la costa ha il
  // filo scuro sotto per leggersi sopra i campi accesi.
  assert.match(implementazione('drawPlaceNames'), /const onPhoto = !synopticChart;/,
    'i toponimi restano scuri sulla carta scura');
  assert.match(html, /id: "base-coast-casing"/, 'la costa non ha il filo scuro sotto');
});

prova('la neve si colora dal bulbo umido, con una fascia mista', () => {
  const codice = [
    'const clamp = (v, a, b) => Math.max(a, Math.min(b, v));',
    tabella('RAIN_STOPS'), tabella('SNOW_STOPS'), tabella('RAIN_CLOUD_STOPS'),
    costante('SNOW_WETBULB_SNOW'), costante('SNOW_WETBULB_RAIN'),
    implementazione('getGrid'), implementazione('sampleNearest'),
    implementazione('sampleBilinear'), implementazione('sampleCoarseBilinear'),
    implementazione('colorFor'), implementazione('fillRasterPixels'),
    'this.RAIN_STOPS = RAIN_STOPS; this.SNOW_STOPS = SNOW_STOPS; this.RAIN_CLOUD_STOPS = RAIN_CLOUD_STOPS;',
    'this.SNOW_WETBULB_SNOW = SNOW_WETBULB_SNOW; this.SNOW_WETBULB_RAIN = SNOW_WETBULB_RAIN;',
    'this.colorFor = colorFor; this.fillRasterPixels = fillRasterPixels;'
  ].join('\n');
  const ctx = { Math, Number, Float32Array, Uint8ClampedArray, Array, Object };
  vm.createContext(ctx);
  vm.runInContext(codice, ctx);
  // Tre colonne: bulbo -2 (neve), 1 (misto), 4 (pioggia). Piove 5 mm ovunque.
  const params = {
    width: 3, height: 1, leftLongitude: 0, rightLongitude: 2,
    topMercator: 0, bottomMercator: 0,
    fieldMeta: { lo1: 0, la1: 0, dx: 1, dy: 1, nx: 3, ny: 1 },
    samplerKind: 'nearest', isWindField: false,
    fieldGrid: new Float32Array([5, 5, 5]),
    info: { stops: ctx.RAIN_STOPS, discrete: true },
    activeLayer: 'rain',
    snowGrid: new Float32Array([-2, 1, 4]),
    snowInfo: { stops: ctx.SNOW_STOPS, discrete: true, snowBelow: ctx.SNOW_WETBULB_SNOW, rainAbove: ctx.SNOW_WETBULB_RAIN }
  };
  const px = ctx.fillRasterPixels(params).pixels;
  const neve = Array.from(ctx.colorFor(5, params.snowInfo)), pioggia = Array.from(ctx.colorFor(5, params.info));
  assert.deepEqual(Array.from(px.slice(0, 3)), neve.slice(0, 3).map(Math.round), 'col bulbo sotto zero non e\' neve');
  assert.deepEqual(Array.from(px.slice(8, 11)), pioggia.slice(0, 3).map(Math.round), 'col bulbo a 4 gradi non e\' pioggia');
  for (let c = 0; c < 3; c += 1) {
    const basso = Math.min(neve[c], pioggia[c]) - 1, alto = Math.max(neve[c], pioggia[c]) + 1;
    assert.ok(px[4 + c] >= basso && px[4 + c] <= alto, 'la fascia mista non sta fra neve e pioggia');
  }
  // Senza bulbo umido (altri campi o dati mancanti) il raster resta quello di prima.
  const senza = ctx.fillRasterPixels(Object.assign({}, params, { snowGrid: null })).pixels;
  assert.deepEqual(Array.from(senza.slice(0, 3)), pioggia.slice(0, 3).map(Math.round));

  // In una carta nuvolosa le tinte pluviometriche rimangono identiche.
  const nuvolosa = ctx.fillRasterPixels({ ...params,
    rainCloudGrid: [100, 100, 100], rainCloudInfo: { stops: ctx.RAIN_CLOUD_STOPS, discrete: false }
  }).pixels;
  assert.deepEqual(nuvolosa, px, 'il velo di nubi non deve scolorire pioggia, misto o neve');

  const testNubi = {
    ...params, width: 5, rightLongitude: 4,
    fieldMeta: { ...params.fieldMeta, nx: 5 },
    fieldGrid: [0, 0, 0.09, NaN, 0.1],
    snowGrid: [0, 0, 0, 0, 0], rainCloudGrid: [0, 100, 75, 100, 100],
    rainCloudInfo: { stops: ctx.RAIN_CLOUD_STOPS, discrete: false }
  };
  const nubi = ctx.fillRasterPixels(testNubi).pixels;
  assert.equal(nubi[3], 0, 'sereno asciutto trasparente');
  assert.equal(nubi[4], nubi[5], 'nubi acromatiche');
  assert.equal(nubi[5], nubi[6], 'nubi acromatiche');
  assert.ok(nubi[7] > nubi[11] && nubi[11] > 0 && nubi[7] <= 110,
    'il velo deve sfumare e comparire anche sotto la soglia pluviometrica visibile');
  assert.equal(nubi[15], 0, 'non disegnare oltre la copertura del campo pioggia');
  assert.ok(nubi[18] - nubi[17] >= 100 && nubi[19] > nubi[7], 'anche la neve più debole deve essere viola, distinta dalle nubi');
  const senzaNubi = ctx.fillRasterPixels({ ...testNubi, rainCloudGrid: null }).pixels;
  assert.equal(senzaNubi[7], 0, 'se manca CLCT non mostrare nubi fittizie');
  const nubiSeparate = ctx.fillRasterPixels({ ...testNubi, activeLayer: 'cloud' }).pixels;
  assert.equal(nubiSeparate[7], 0, 'la composizione va applicata solo alla carta pioggia');
});

prova('i lampi solo dove il modello ha il segnale convettivo', () => {
  const griglia = implementazione('grigliaEffetti');
  assert.match(html, /const EFFETTI_LAMPO_INDICE = (\d+);/);
  assert.ok(Number(html.match(/const EFFETTI_LAMPO_INDICE = (\d+);/)[1]) >= 40,
    'la soglia del lampo e\' troppo bassa');
  assert.match(griglia, /temporale: Number\.isFinite\(c\) && c >= EFFETTI_LAMPO_INDICE/,
    'un nucleo diventa temporale senza l\'indice convettivo');
  assert.match(griglia, /getGrid\(data\.convection_prob\)/, 'il lampo non legge l\'indice del modello');
  const ciclo = implementazione('cicloEffetti');
  assert.match(ciclo, /griglia\.nuclei\.filter\(function \(nucleo\) \{ return nucleo\.temporale; \}\)/,
    'i lampi possono cadere in nuclei senza segnale');
  // Neve dal bulbo umido, con la stessa soglia del raster.
  assert.match(griglia, /getGrid\(data\.wetbulb\)/, 'i fiocchi non seguono il bulbo umido');
  const fase = implementazione('fasePrecipitazioneEffetti');
  assert.match(fase, /bulbo <= SNOW_WETBULB_SNOW/, 'i fiocchi devono usare la soglia del raster');
  assert.match(fase, /bulbo >= SNOW_WETBULB_RAIN/, 'le gocce devono usare la soglia del raster');
  assert.match(griglia, /fasePrecipitazioneEffetti\(/, 'la griglia deve usare le soglie condivise');
  assert.match(implementazione('setLayer'), /if \(nextLayer === "rain" && activeLayer !== "rain" && showParticles\) \{[\s\S]*?showParticles = false;[\s\S]*?stopParticles\(\);/,
    'le scie automatiche del vento si confondono con le gocce');
  const attivi = implementazione('effettiAttivi');
  assert.match(attivi, /activeLayer === "rain"/, 'gli effetti escono dal campo della pioggia');
  assert.match(attivi, /!prefersReducedMotion/, 'gli effetti ignorano le animazioni ridotte');
  assert.match(attivi, /!synopticChart/, 'gli effetti finiscono sulla carta sinottica');
  assert.match(implementazione('drawVectors'), /avviaEffettiPioggia\(\);/, 'gli effetti non partono mai');
});

prova('i valori sulle citta\' sono quelli della scheda del punto', () => {
  const bollino = implementazione('valoreBollino');
  assert.match(bollino, /fieldValue\(activeLayer, punto\.gx, punto\.gy\)/,
    'il bollino non legge il valore come la scheda del punto');
  assert.match(bollino, /info\.categorical\) return null/, 'il bollino compare sulle classi');
  assert.match(bollino, /activeLayer === "rain" && valore < 0\.1\) return null/, 'il bollino mostra la pioggia assente');
  assert.match(implementazione('drawPlaceNames'), /valoreBollino\(place\.lon, place\.lat\)/,
    'i nomi delle citta\' non portano il valore');
  assert.match(html, /data-toggle="cityvalues"/, 'manca l\'interruttore dei valori sulle citta\'');
  assert.match(html, /let showIsobars = true;/, 'le isobare con A e B non sono accese da subito');
  const sonda = implementazione('collegaSonda');
  assert.match(sonda, /e\.pointerType !== "mouse"/, 'la sonda segue anche il dito che trascina la mappa');
});

prova('la dissolvenza passa fra due ore vere e rispetta le animazioni ridotte', () => {
  const prepara = implementazione('preparaDissolvenza');
  assert.match(prepara, /prefersReducedMotion/, 'la dissolvenza ignora le animazioni ridotte');
  assert.match(prepara, /prima\.chiave !== chiaveRaster\(\) \|\| prima\.indice === currentIndex/,
    'la dissolvenza parte anche cambiando campo o restando sulla stessa ora');
  const pubblica = implementazione('publishWeatherRaster');
  assert.match(pubblica, /preparaDissolvenza\(\);[\s\S]*?updateImage\(\{ url: url, coordinates: coordinates \}\);[\s\S]*?ricordaRaster\(url, coordinates, width, height\);/,
    'la dissolvenza non prepara l\'ora vecchia prima di caricare la nuova');
  assert.match(implementazione('chiudiDissolvenza'), /"weather-prev-layer", "visibility", "none"/,
    'l\'ora vecchia resta accesa sotto la nuova');
  // Chi ridipinge il campo annulla la dissolvenza in corso: senza, cambiando
  // campo durante il play il vento restava colorato sotto le scie.
  assert.match(implementazione('applyWeatherPaint'), /annullaDissolvenza\(\);/,
    'ridipingere il campo non annulla la dissolvenza in corso');
  assert.match(implementazione('annullaDissolvenza'), /clearTimeout\(dissolvenzaTimer\);[\s\S]*chiudiDissolvenza\(\);/);
});

prova('gocce e fiocchi restano nella propria fase durante interi fotogrammi', () => {
  const html = fs.readFileSync(process.env.MAPPE_UNDER_TEST || path.join(__dirname, "../../mappe.html"), "utf8");
  const section = html.slice(html.indexOf("      const EFFETTI_PASSO_PX"), html.indexOf("      function clearVectors()"));
  assert.match(section, /function cicloEffetti/);

  function scenario(width, height) {
    // La simulazione esercita il vero ciclo JS e intercetta i tratti del canvas.
    // Celle del modello (nearest): pioggia | asciutto | neve | mista | ignota.
    const source = { loaded: true, previous: "none" };
    const draws = [];
    const screenToLon = (x) => x / width * 5 - 0.5;
    const screenToLat = (y) => (2 * Math.atan(Math.exp((1 - y / height) * 0.01)) - Math.PI / 2) * 180 / Math.PI;
    const map = {
      unproject([x, y]) { return { lng: screenToLon(x), lat: screenToLat(y) }; },
      getSource() { return {}; },
      isSourceLoaded() { return source.loaded; },
      getLayoutProperty() { return source.previous; }
    };
    const canvas = {
      clearRect() { draws.length = 0; },
      save() {}, restore() {}, beginPath() {},
      moveTo(x, y) { this.head = [x, y]; },
      lineTo(x, y) { this.tail = [x, y]; },
      stroke() { draws.push({ kind: "rain", x: [this.head[0], this.tail[0]], y: [this.head[1], this.tail[1]], radius: this.lineWidth / 2 }); },
      arc(x, y, radius) { this.circle = { kind: "snow", x: [x], y: [y], radius }; },
      fill() { draws.push(this.circle); }
    };
    const meta = { nx: 5, ny: 2, lo1: 0, la1: screenToLat(0), dx: 1, dy: screenToLat(0) };
    const data = { meta, rain: [3, 0, 3, 3, 3, 3, 0, 3, 3, 3], wetbulb: [3, 3, 0, 1, NaN, 3, 3, 0, 1, NaN] };
    const raster = {
      coordinate: [[-0.5, screenToLat(0)], [4.5, screenToLat(0)], [4.5, 0], [-0.5, 0]],
      raw: true, data, width: width, height: height, chiave: "rain"
    };
    const context = vm.createContext({
      map, effectsContext: canvas, window: { innerWidth: width, innerHeight: height },
      currentData: data, ultimoRaster: raster, lastRasterSignature: "raster",
      activeLayer: "rain", weatherView: "forecast", synopticChart: false, prefersReducedMotion: false,
      document: { hidden: false }, isMapMoving: false, modelRasterPending: false,
      effettiVista: 0, useNearestCell: true,
      RAIN_STOPS: [{ v: 0 }, { v: 0.1 }], SNOW_WETBULB_SNOW: 0.5, SNOW_WETBULB_RAIN: 1.5,
      getGrid: (arr) => arr,
      windUV: () => ({ u: 9, v: 0 }),
      sampleNearest: (arr, gx) => arr?.[Math.max(0, Math.min(4, Math.round(gx)))],
      sampleBilinear() { throw new Error("il raster è in modalità griglia nativa"); },
      isMobile: () => width < 600,
      chiaveRaster: () => "rain",
      requestAnimationFrame: () => 1,
    });
    vm.runInContext(section + "\nlet seme = 1982; Math.random = () => ((seme = (Math.imul(seme, 1664525) + 1013904223) >>> 0) / 4294967296);", context);
    const run = (source) => vm.runInContext(source, context);
    assert.equal(run("fasePrecipitazioneEffetti(0.099, -1)"), 1);
    assert.equal(run("fasePrecipitazioneEffetti(0.1, 0.5)"), 3);
    assert.equal(run("fasePrecipitazioneEffetti(0.1, 1.5)"), 2);
    assert.equal(run("fasePrecipitazioneEffetti(3, 1)"), 1);
    assert.equal(run("fasePrecipitazioneEffetti(3, NaN)"), 1);
    assert.equal(run("fasePrecipitazioneEffetti(NaN, -1)"), 1);

    // Il centro è bagnato, ma parte della coda esce; attraversamento e bordo
    // sono verificati anche se le estremità cadono entrambe in pioggia.
    assert.equal(run("improntaEffettiDentro(grigliaEffetti(), 20, 20, 21, 21, -1, 20, 1, EFFETTI_PIOGGIA)"), false);
    assert.equal(run("improntaEffettiDentro(grigliaEffetti(), 20, 20, 23, 23, 18, 19, 1, EFFETTI_PIOGGIA)"), true);
    assert.equal(run("improntaEffettiDentro({w: 15, h: 15, fasi: new Uint8Array(225), campionaFase: x => x >= 5 && x < 6 ? 1 : 2}, 3, 7, 9, 7, 9, 7, 0, EFFETTI_PIOGGIA)"), false);

    let rain = 0, snow = 0;
    for (let frame = 1; frame <= 140; frame += 1) {
      run("cicloEffetti(" + (100 + frame * 34) + ")");
      for (const draw of draws) {
        const margin = 1; // localizzazione al pixel, verifica conservativa
        const left = Math.min(...draw.x) - draw.radius;
        const right = Math.max(...draw.x) + draw.radius;
        const top = Math.min(...draw.y) - draw.radius;
        const bottom = Math.max(...draw.y) + draw.radius;
        assert.ok(top >= 0 && bottom < height);
        if (draw.kind === "rain") {
          assert.ok(left >= 0 && right <= width / 5 + margin, "tratto pioggia sconfinato: " + right);
          rain += 1;
        } else {
          assert.ok(left >= width * 2 / 5 - margin && right <= width * 3 / 5 + margin,
            "fiocco sconfinato: " + left + " " + right);
          snow += 1;
        }
      }
    }
    assert.ok(rain > 100 && snow > 100, "sia pioggia sia neve devono restare animate");

    source.loaded = false;
    run("cicloEffetti(5000)");
    assert.equal(draws.length, 0, "il nuovo passo non anima sopra il raster in caricamento");
    source.loaded = true;
    source.previous = "visible";
    run("cicloEffetti(5040)");
    assert.equal(draws.length, 0, "nessuna particella durante la dissolvenza");
    source.previous = "none";
    context.currentData = { ...data };
    run("cicloEffetti(5080)");
    assert.equal(draws.length, 0, "non riusare l'impronta della scadenza precedente");

    run("Math.random = () => 0");
    assert.equal(run("cellaACaso({totale: 1, cumulata: Float64Array.of(0, 0, 1, 1)})"), 2);
    console.log(width + "x" + height + ": " + rain + " trattini e " + snow + " fiocchi confinati");
  }

  scenario(1000, 300);
  scenario(400, 640);
});

prova('simbologia DWD: forme piene, lati corretti e coppia sulle occlusioni brevi', () => {
  const calls = [];
  const ctx = {
    window: {innerWidth: 1200, innerHeight: 700},
    isMobile: () => false,
    strokeFrontLine(points, kind, alpha, scale, probable, spacing) {
      calls.push({kind, probable, spacing});
    },
    frontInk: kind => kind,
    drawFrontPip(x, y, angle, kind, side, color, alpha, scale) {
      calls.push({x, angle, kind, side, color, scale});
    },
  };
  vm.createContext(ctx);
  vm.runInContext(implementazione('walkFront') + '\n' + implementazione('drawFrontStyled'), ctx);
  const draw = (kind, start, end, probable = false) => {
    calls.length = 0;
    ctx.drawFrontStyled([{x: start, y: 120}, {x: end, y: 120}], kind, 1, 1, probable);
    return calls.slice();
  };
  const arc = draw('occluded', 100, 145, true);
  assert.deepEqual(arc.map(x => x.kind), ['occluded', 'triangle', 'semicircle']);
  assert.deepEqual(arc.slice(1).map(x => [x.side, x.color]), [[1, 'occluded'], [1, 'occluded']]);
  assert.ok(arc[0].probable, 'non si perde il tratteggio del fronte probabile');
  assert.deepEqual(draw('stationary', 100, 145).slice(1).map(x => [x.side, x.color]), [[1, 'cold'], [-1, 'warm']]);
  assert.ok(draw('warm', 100, 212).slice(1).every(x => x.side === -1 && x.kind === 'semicircle'));
  assert.ok(draw('cold', 100, 212).slice(1).every(x => x.side === 1 && x.kind === 'triangle'));
  assert.equal(draw('occluded', 100, 107).length, 1, 'sotto la risoluzione leggibile: linea, non falso triangolo');
  const clipped = draw('occluded', -125, 160);
  assert.ok(clipped.slice(1).every(x => x.x >= -18), 'rispetta il ritaglio del pannello');
  ctx.isMobile = () => true;
  assert.equal(draw('cold', 100, 212)[0].spacing, 28);
  assert.match(implementazione('drawFrontPip'), /closePath\(\);[\s\S]*?fill\(\);/, 'il semicerchio è pieno');
  assert.match(html, /aria-label="Legenda dei fronti sinottici" hidden/);
  assert.match(implementazione('drawFrontsCanvas'), /frontSlice\(points, t0, t1, coordinates\), segType/);
});

console.log(ok ? 'ESITO: SUPERATO' : 'ESITO: DA RIVEDERE');
process.exitCode = ok ? 0 : 1;
