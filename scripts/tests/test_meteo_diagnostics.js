"use strict";

const assert = require("node:assert/strict");
const {grid} = require("../../meteo-diagnostics.js");

const R = 6371008.8;
const RAD = Math.PI / 180;
const NX = 7, NY = 7;
const I = 3 * NX + 3;
function fixture(centreLat, meteorology) {
  const d = 0.2;
  const level = {level: "925 hPa", nx: NX, ny: NY, dx: d, dy: d,
    la1: centreLat + 3 * d, la2: centreLat - 3 * d, t: [], u: [], v: []};
  for (let row = 0; row < NY; row++) {
    for (let col = 0; col < NX; col++) {
      const {t=0, u=0, v=0} = meteorology(col - 3, 3 - row);
      level.t.push(t); level.u.push(u); level.v.push(v);
    }
  }
  return level;
}
function close(actual, expected, tolerance=1e-5) {
  assert.ok(Number.isFinite(actual), "valore non finito");
  assert.ok(Math.abs(actual - expected) < tolerance, `${actual} ≠ ${expected}`);
}

const zero = fixture(37.5, () => ({t: 10, u: 2}));
close(grid("tadv925", zero)[I], 0);
close(grid("conv925", zero)[I], 0);

const zonal = fixture(38, (x) => ({t: x * 2, u: 10}));
const northBounds = {...zonal, la1: zonal.la1 + zonal.dy / 2};
const equator = fixture(0, (x) => ({t: x * 2, u: 10}));
const expectedZonal = -3600 * 20 / (R * 0.2 * RAD);
close(grid("tadv925", zonal)[I], expectedZonal / Math.cos(38 * RAD));
close(grid("tadv925", northBounds)[I], grid("tadv925", zonal)[I]);
close(grid("tadv925", equator)[I], expectedZonal);

const meridian = fixture(38, (x, y) => ({t: 3 * y, v: -10}));
close(grid("tadv925", meridian)[I], 3600 * 30 / (R * 0.2 * RAD));

const sink = fixture(0, (x, y) => ({u: -2 * x, v: -3 * y}));
const expectedSink = 1e5 * (2 + 3 * Math.cos(0.2 * RAD)) / (R * 0.2 * RAD);
close(grid("conv925", sink)[I], expectedSink);
const source = fixture(0, (x, y) => ({u: 2 * x, v: 3 * y}));
close(grid("conv925", source)[I], -expectedSink);

const uniformNorth = fixture(38, () => ({v: 10}));
close(grid("conv925", uniformNorth)[I], 1e6 * Math.tan(38 * RAD) / R, 1e-6);

const withHoles = fixture(38, (x, y) => ({t: x + y, u: 3, v: 4}));
withHoles.t[I - NX] = null;
withHoles.v[I - NX] = null;
withHoles.t[I - 2] = NaN;
const temp = grid("tadv925", withHoles), wind = grid("conv925", withHoles);
assert.ok(temp instanceof Float32Array && wind instanceof Float32Array);
assert.ok(Number.isNaN(temp[I]) && Number.isNaN(wind[I]), "non passare sopra dati mancanti");
assert.ok(Number.isNaN(temp[I - 1]), "NaN nel vicino mascherato");
for (let index = 0; index < NX; index++) assert.ok(Number.isNaN(temp[index]), "bordo non estrapolato");
assert.ok(Number.isFinite(temp[I + 1]));
assert.strictEqual(grid("tadv925", withHoles), temp, "i ridisegni riusano la cache");
assert.notStrictEqual(grid("tadv925", withHoles), wind);

const typed = fixture(38, () => ({u: 1, v: 2}));
for (const key of ["t", "u", "v"]) typed[key] = Float32Array.from(typed[key]);
close(grid("tadv925", typed)[I], 0);
assert.strictEqual(grid("foo", typed), null);
assert.strictEqual(grid("conv925", {...typed, level: "850 hPa"}), null);
assert.strictEqual(grid("conv925", {...typed, dx: 0}), null);
assert.strictEqual(grid("conv925", {...typed, la2: 99}), null);
assert.strictEqual(grid("conv925", {...typed, u: [1]}), null);
assert.strictEqual(grid("conv925", {...typed, v: Array(NX * NY).fill(null)}), null);

console.log("PASS: avvezione, convergenza sferica, segni, quote, bordi, dati mancanti e cache");

