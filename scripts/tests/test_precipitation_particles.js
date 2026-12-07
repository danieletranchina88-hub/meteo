"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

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
