'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const html = fs.readFileSync(path.join(__dirname, '../../index.html'), 'utf8');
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
const ctx = { document, state, Blob, setTimeout() {}, URL: {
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
assert.deepEqual(sample(state.series.wind10), [18,18,18,18,0,null,0.036000000000000004]);
assert.deepEqual(sample(state.series.direction10).map(ctx.compass), ['N','S','O','E','—','—','N']);
ctx.renderDirection(state.series.direction10, state.series.wind10);
const cells = strip.innerHTML.split('<div class="direction-cell"').slice(1);
assert.deepEqual(cells.map(cell => cell.match(/rotate\((\d+)deg\)/)?.[1] ?? null),
  ['180','0','90','270',null,null,'180']);
assert.match(cells[0], /aria-label="[^"]*Da N, verso S"/);
assert.match(cells[4], /Calma di vento"[^>]*>—<\/span>/);
assert.match(cells[5], /Direzione non disponibile"[^>]*>—<\/span>/);
assert.match(html, /Le frecce seguono il flusso; tabella e CSV indicano la provenienza\./);

(async () => {
  download.onclick();
  const [header, ...rows] = (await blob.text()).split('\r\n').map(line => line.split(';'));
  const d = header.indexOf('Direzione di provenienza °');
  const w = header.indexOf('Vento km/h');
  assert.deepEqual(sample(rows).map(row => row[d]), ['0,00','180,00','270,00','90,00','','','0,00']);
  assert.deepEqual(sample(rows).map(row => row[w]), ['18,00','18,00','18,00','18,00','0,00','','0,04']);
  console.log('PASS home wind: flow arrows, provenance CSV, calm, missing and light wind');
})().catch(error => { console.error(error); process.exitCode = 1; });
