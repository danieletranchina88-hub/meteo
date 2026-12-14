'use strict';
// Regressioni della previsione locale e della ricerca condivisa con le mappe.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {placeIndex, searchKey} = require('../../forecast-cache.js');
const read = file => fs.readFileSync(path.join(__dirname,'../..',file),'utf8').replace(/\r\n/g,'\n');
const home = read('index.html');
const map = read('mappe.html');
const radar = read('radar.html');

const towns = placeIndex([],[]);
assert.equal(towns.length,391);
assert.equal(searchKey('Cefalù'),searchKey(' CEFALU '));
assert.equal(searchKey('Giardini-Naxos'),searchKey('Giardini Naxos'));
assert.ok(towns.some(([name])=>name==='Bagheria'));
for (const [name,lat,lon] of towns) {
  assert.ok(lat>35 && lat<39.1 && lon>11.8 && lon<15.8, name);
}
const palermo = ['Palermo',38.1157,13.3615];
const all = placeIndex([palermo],[['PALERMO',38,13],['Roma',41.9,12.5]]);
assert.equal(all.length,392);
assert.equal(all[0],palermo);

function extract(source, start, stop) {
  const from = source.indexOf(start), to = source.indexOf(stop,from+1);
  assert.ok(from>=0 && to>from,start);
  return source.slice(from,to);
}
const context = vm.createContext({URL,URLSearchParams,Intl,Date});
vm.runInContext(extract(home,'function finite(value)','function valueOrNull')+
  extract(home,'function hourlyGraph(indices)','function renderHours()'),context);
context.state={series:{temperature2m:[0,1,null,4,3]}};
const graph=context.hourlyGraph([0,1,2,3,4]);
assert.equal((graph.match(/<circle /g)||[]).length,4);
assert.equal((graph.match(/<path d="M/g)||[]).length,4);
assert.doesNotMatch(graph,/NaN|Infinity/);
assert.equal(context.hourlyGraph([2]),'');

context.location={origin:'https://example.org',pathname:'/meteo/index.html'};
context.state={latitude:38.1157,longitude:13.3615,locationName:'Centro & porto'};
context.dates=[new Date('2026-10-25T00:00:00Z'),new Date('2026-10-25T01:00:00Z')];
context.selectedHour=1;
vm.runInContext(extract(home,'const placeParams =','$("share").onclick'),context);
const link=new URL(context.permalink());
assert.equal(link.searchParams.get('name'),'Centro & porto');
assert.equal(link.searchParams.get('valid'),context.dates[1].toISOString());
assert.equal(link.searchParams.get('lat'),'38.1157');
assert.match(map,/params\.set\("valid",valid\.toISOString\(\)\)/);
assert.match(radar,/home\.set\("valid",time\)/);

(async()=>{
  let requests=0;
  context.state.manifest={runTime:'2026-12-14T00:00:00Z'};
  context.fetchJsonResource=async () => {requests++;return {runTime:'2026-12-14T00:00:00Z'};};
  vm.runInContext(extract(home,'const tiles = new Map();','$("download").onclick'),context);
  await Promise.all([context.getTile('a'),context.getTile('a')]);
  assert.equal(requests,1);
  await context.getTile('a');
  assert.equal(requests,1);
  context.state.manifest.runTime='2026-12-14T12:00:00Z';
  await assert.rejects(context.getTile('a'),/aggiornamento dati in corso/);
  assert.equal(requests,2);
  console.log('OK · località, dati mancanti, ora del link, cache e cicli distinti');
})().catch(err=>{console.error(err);process.exitCode=1;});
