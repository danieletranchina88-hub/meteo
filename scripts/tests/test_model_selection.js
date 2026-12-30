'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync(require('node:path').join(__dirname, '../../mappe.html'), 'utf8');
function fn(name) {
  const offset = html.search(new RegExp('      (?:async )?function ' + name + '\\('));
  assert(offset >= 0);
  return html.slice(offset, html.indexOf('\n      }', offset) + 8);
}
const row = (h, file) => ({
  file, runTime: '2026-12-04T00:00:00Z', validTime: '2026-12-04T' + h + ':00:00Z',
  upperFile: 'runs/run/upper_' + Number(h) + '.json.gz'
});
function fixture() {
  const original = row('07', 'step_7.bin.gz');
  const eu = [row('06','runs/run/step_6.bin.gz'), row('09','runs/run/step_9.bin.gz')];
  const ctx = {
    console: {error(){}}, Date, AbortSignal,
    activeModel:'icon2i', catalog:[original], currentIndex:0,
    currentData:{temp:[19],meta:original}, MODEL_INFO:{
      icon2i:{label:'ICON-2I', directory:'italia'},
      iconeu:{label:'ICON-EU', directory:'eu'}
    },
    MODEL_DOMAIN:{west:3,south:33.7,east:22,north:48.9},
    activeLayer:'wind', selectedLevel:'925', selectedPoint:null, showFusion:true, showFronts:true, frontFrameStep:{old:true},
    showParticles:false, weatherView:'forecast', modelSwitchInFlight:false,
    loadingToken:3, weatherFrameEpoch:8, rasterPublishToken:0, rasterRenderToken:0,
    map:null, modelRasterPending:false, pendingSliderIndex:2, deferredSliderIndex:3, pendingRasterCallback:null, pendingRenderReady:null, lastRasterSignature:'a',
    explicitLoadInFlight:false, upperData:{}, stormData:{}, upperIndex:0, stormIndex:0,
    expertBulletinPromise:{}, stepResources:new Map(), extraResources:new Map(), weatherFrames:new Map(), prefetchFailures:new Map(),
    parseCatalogDate:x=>x && new Date(x.validTime),
    fetch:async () => ({ok:true, json:async()=>eu}), hasLayerData:()=>true, frontsAvailable:()=>false
  };
  ctx.cacheStep = (i,d) => ctx.stepResources.set(i,d);
  ctx.requests = [];
  ctx.switchEvents = [];
  ctx.Event = class { constructor(type) { this.type = type; } };
  ctx.document = {dispatchEvent:event => ctx.switchEvents.push(
    [event.type, ctx.activeModel, ctx.currentData.meta.lo1])};
  ctx.requestPreparedStep = async url => {
    ctx.requests.push(url);
    return {temp:[13],meta:{...eu[0],lo1:-20,la1:69,dx:.125,dy:.125,nx:521,ny:305}};
  };
  ctx.activeExtraKind = ()=>'upper';
  for (const name of ['setPlaying','updateModelUi','showLoading','hideLoading','stopParticles','toast',
    'clearVectors','refreshModelDomain','closeReadout','modelTimelineUi','updateTimeUi','updateLayerUi','updateBulletinUi',
    'updateLegend','renderWeather','updateIsobars','updateMapPresentation','updateStationMarkers','requestUpperData',
    'requestStormData','startParticles','requestVectorRender','refreshSelectedPoint','scheduleFrameWarmup','closeDrawerOnMobile']) ctx[name]=()=>{};
  vm.createContext(ctx);
  for (const name of ['validateForecastTimes','forecastFileUrl','requestModelCatalog','closestModelStep','setModel','forecastDomain','extraKey']) vm.runInContext(fn(name),ctx);
  return ctx;
}
(async () => {
  const ctx = fixture();
  assert.equal(await ctx.setModel('iconeu'), true);
  assert.deepEqual(ctx.switchEvents, [['forecast-model-changed','iconeu',-20]]);
  assert.deepEqual(ctx.requests, ['eu/runs/run/step_6.bin.gz']);
  assert.equal(ctx.activeLayer,'wind');
  assert.equal(ctx.selectedLevel,'925');
  assert.equal(ctx.currentData.temp[0],13);
  assert.equal(ctx.upperData,null);
  assert.equal(ctx.showFusion,false);
  assert.equal(ctx.extraKey(0,'upper'),'eu/runs/run/upper_6.json.gz');
  assert.deepEqual({...ctx.forecastDomain()},{west:-20,east:45,south:31,north:69});
  const failed = fixture(), old = failed.currentData;
  failed.requestPreparedStep = async () => ({temp:[13],meta:{validTime:'wrong run'}});
  assert.equal(await failed.setModel('iconeu'),false);
  assert.equal(failed.activeModel,'icon2i');
  assert.equal(failed.currentData,old);
  assert.deepEqual(failed.switchEvents, []);
  assert.equal(failed.modelSwitchInFlight,false);
  const hostile = fixture();
  hostile.fetch = async () => ({ok:true,json:async()=>[row('06','../step.bin.gz')]});
  assert.equal(await hostile.setModel('iconeu'),false);
  assert.deepEqual(hostile.requests,[]);
  console.log('PASS model choice: time, pressure level, bounds, paths and failed switch');
})().catch(error => { console.error(error); process.exitCode = 1; });

// Exercise the real search handlers against both model domains.
(() => {
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const root = path.join(__dirname, "../..");
const modern = fs.readFileSync(path.join(root, "modern-ui.js"), "utf8");
const atlas = fs.readFileSync(path.join(root, "mappe.html"), "utf8");
const forecastCache = require(path.join(root, "forecast-cache.js"));
class Target {
  constructor() { this.hidden = true; this.value = ""; this.children = []; this.events = {}; }
  addEventListener(name, fn) { this.events[name] = fn; }
  emit(name, event = {}) { this.events[name]?.(event); }
  setAttribute() {}
  append(el) { this.children.push(el); }
  replaceChildren() { this.children = []; }
  querySelector() { return this.children.find(x => x.tag === "button"); }
  click() { this.emit("click"); }
}
const query = new Target(), results = new Target(), document = new Target();
document.getElementById = id => ({ "place-query":query, "place-results":results }[id]);
document.createElement = tag => Object.assign(new Target(), {tag});
const italian = {west:3, south:33.7, east:22, north:48.9};
const european = {west:-20, south:31, east:45, north:69};
const fly = [], points = [];
const scope = vm.createContext({document, window:{ForecastCache:forecastCache},
  localStorage:{getItem:()=>JSON.stringify([["Madrid",40.42,-3.69]])},
  weatherView:"forecast", activeModel:"icon2i", currentData:{meta:{}},
  map:{flyTo:v=>fly.push(v)}, prefersReducedMotion:true, showPoint:(...v)=>points.push(v)});
scope.forecastDomain = () => scope.activeModel === "iconeu" && scope.currentData?.meta ? european : italian;
scope.placeNames = [
  {name:"Berlino",lat:52.52,lon:13.41}, {name:"Madrid",lat:40.42,lon:-3.69},
  {name:"Almería",lat:36.84,lon:-2.46}, {name:"Misiliscemi",lat:37.96,lon:12.52},
  ...Array.from({length:8},(_,i)=>({name:"Test "+i,lat:50+i/10,lon:14})),
  {name:"Test Sicilia",lat:38,lon:14}
];
const start = modern.indexOf("  const query=document.getElementById('place-query')");
const end = modern.indexOf("\n})();", start);
assert.ok(start !== -1 && end > start);
vm.runInContext(modern.slice(start,end),scope);
const buttons=()=>results.children.filter(x=>x.tag==="button").map(x=>x.textContent);
const search=value=>{query.value=value;query.emit("input");return buttons();};
for(const name of ["Berlino","Madrid"]) assert.deepEqual(search(name),[]);
assert.ok(search("Misiliscemi").includes("Misiliscemi"));
assert.deepEqual(search("test"),["Test Sicilia"],"filter before truncating to seven");
assert.deepEqual(search(""),[],"saved-place filter is preserved");
scope.activeModel="iconeu";
assert.deepEqual(search("Berlino"),["Berlino"]);
assert.deepEqual(search("almeria"),["Almería"]);
assert.deepEqual(search("Madrid"),["Madrid"]);
const stale = results.querySelector();
scope.activeModel="icon2i";
stale.click();
assert.equal(fly.length,0);
assert.deepEqual(buttons(),[]);
scope.activeModel="iconeu";document.emit("forecast-model-changed");
assert.deepEqual(buttons(),["Madrid"]);
query.emit("keydown",{key:"Enter"});
assert.equal(points.length,1); assert.equal(fly.length,1); assert.equal(results.hidden,true);
query.emit("keydown",{key:"Enter"}); assert.equal(fly.length,1,"do not select a hidden result");
scope.currentData=null;
assert.deepEqual(search("Madrid"),["Madrid"],"do not use Italian bounds during EU loading");
scope.weatherView="satellite";scope.activeModel="icon2i";
assert.deepEqual(search("Berlino"),["Berlino"]);
query.emit("keydown",{key:"Enter"});
assert.equal(fly.length,2); assert.equal(points.length,1,"observed view must not request a forecast point");
assert.match(atlas,/currentData = next;\s*currentIndex = nextIndex;\s*document\.dispatchEvent\(new Event\("forecast-model-changed"\)\)/);
console.log("Atlas place search: model coverage, ranking, keyboard, switch and satellite OK");
})();
(() => {
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const root = path.join(__dirname, '../..');
const html = fs.readFileSync(path.join(root,'mappe.html'),'utf8');
const {ResourceCache} = require(path.join(root,'forecast-cache.js'));
const oldRun = '2026-12-29T12:00:00Z', newRun = '2026-12-30T00:00:00Z';
const row = {file:'step_36.bin.gz', hour:36, runTime:oldRun, validTime:'2026-12-31T00:00:00Z'};
const nextRow = {...row, runTime:newRun, validTime:'2026-12-31T12:00:00Z'};
const original = {temp:[19],meta:{runTime:oldRun,validTime:'2026-12-29T12:00:00Z'}};
const payload = meta => ({temp:[13],meta});
function fixture(kind=null, layer='temp') {
 const ctx = {catalog:[{...row,file:'step_0.bin.gz',hour:0,validTime:oldRun},row],currentData:original,currentIndex:0,
   activeModel:'icon2i',MODEL_INFO:{icon2i:{directory:'italia'}},activeLayer:layer,
   activeExtraKind:()=>kind,stepResources:new ResourceCache(),extraResources:new ResourceCache(),
   weatherView:'forecast',modelSwitchInFlight:false,loadingToken:0,rasterPublishToken:0,rasterRenderToken:0,
   pendingRasterCallback:null,lastRasterSignature:'',explicitLoadInFlight:false,stepReady:()=>false,
   showParticles:false,console:{error(){}},document:{getElementById:()=>({})},
   ui:{slider:{value:'1',setAttribute:(k,v)=>{ctx.ariaValue=v;}},timeLabel:{textContent:'ora precedente'}},requests:0,extraRequests:0,commits:[],notices:[],playing:true,alerts:0,
   requestPreparedStep:async()=>{ctx.requests++;return payload(row);},
   fetchJsonResource:async()=>{ctx.extraRequests++;return {...row};},
   renderWeather:(_warm,ready)=>{ctx.commits.push(ctx.currentData.meta);ready?.();},
   toast:t=>ctx.notices.push(t),setPlaying:v=>{ctx.playing=v;},updateBufferUi:()=>{ctx.alerts++;},
   compactUpperData:()=>{},showLoading:()=>{},hideLoading:()=>{},aggiornaTrattoPercorso:()=>{},
 };
 for(const name of ['updateTimeUi','updateLayerUi','updateBulletinUi','updateLegend','updateIsobars','updateMapPresentation','requestVectorRender','refreshSelectedPoint','prefetchWholeRun','scheduleFrameWarmup'])ctx[name]=()=>{};
 vm.createContext(ctx);
 vm.runInContext('let forecastMismatchCatalog = null;',ctx);
 for(const name of ['validateForecastTimes','forecastFileUrl','markForecastMismatch','fetchStep','extraKey','fetchExtra','isDiagnostic925','loadStep','prefetchStep','requestStormData','requestUpperData']){
   const start=html.search(new RegExp('      (?:async )?function '+name+'\\('));
   if(start>=0)vm.runInContext(html.slice(start,html.indexOf('\n      }',start)+8),ctx);
 }
 return ctx;
}
(async()=>{
 for(const meta of [nextRow,{...row,validTime:nextRow.validTime},{...row,runTime:newRun}, {}, {...row,validTime:'invalid'}]){
  const ctx=fixture();ctx.requestPreparedStep=async()=>payload(meta);
  assert.equal(await ctx.loadStep(1),false,'reject mismatched binary forecast before commit');
  assert.equal(ctx.currentData,original);assert.equal(ctx.currentIndex,0);assert.equal(ctx.ui.slider.value,'0');assert.equal(ctx.ariaValue,'ora precedente');
  assert.equal(ctx.stepResources.has(1),false);assert.equal(ctx.commits.length,0);assert.equal(ctx.playing,false);
  assert.match(ctx.notices.at(-1),/aggiorna la pagina/);
 }
 const reverse=fixture();reverse.catalog[1]=nextRow;
 reverse.requestPreparedStep=async()=>payload(row);
 assert.equal(await reverse.loadStep(1),false);assert.equal(reverse.stepResources.has(1),false);
 const good=fixture();
 assert.match(good.forecastFileUrl('icon2i', row, row.file), /\?run=2026-12-29T12%3A00%3A00Z$/);
 assert.notEqual(good.forecastFileUrl('icon2i', row, row.file),good.forecastFileUrl('icon2i',nextRow,row.file));
 assert.equal(await good.loadStep(1),true);assert.equal(await good.loadStep(1),true);
 assert.equal(good.requests,1);assert.equal(good.commits.length,2);assert.equal(good.currentIndex,1);
 for(const [kind,layer] of [['upper','tadv925'],['upper','t850'],['storm','cape']]){
  for(const meta of [nextRow,{...row,validTime:nextRow.validTime},{}]){
   const ctx=fixture(kind,layer);ctx.fetchJsonResource=async()=>meta;
   assert.equal(await ctx.loadStep(1),false,kind+' mismatch cannot advance');
   assert.equal(ctx.currentData,original);assert.equal(ctx.currentIndex,0);assert.equal(ctx.extraResources.has(ctx.extraKey(1,kind)),false);
  }
  const ctx=fixture(kind,layer);assert.equal(await ctx.loadStep(1),true);assert.equal(await ctx.loadStep(1),true);
  assert.equal(ctx.extraRequests,1);assert.equal(ctx.requests,1);
 }
 const prefetch=fixture();prefetch.prefetchFailures=new Map();prefetch.trimMobileSteps=()=>{};
 prefetch.requestPreparedStep=async()=>payload(nextRow);
 await prefetch.prefetchStep(1,prefetch.catalog);
 assert.equal(prefetch.stepResources.has(1),false);assert.equal(prefetch.prefetchFailures.has(1),true);
 assert.equal(prefetch.alerts,1);assert.equal(prefetch.commits.length,0);
 for (const [kind,method,layer] of [['upper','requestUpperData','t850'],['storm','requestStormData','cape']]) {
  const ctx=fixture(kind,layer);ctx.selectedLevel='850';ctx[kind+'Data']={old:true};ctx[kind+'Index']=0;
  ctx.setLayer=key=>{ctx.activeLayer=key;};ctx.fetchJsonResource=async()=>nextRow;
  ctx[method]();await new Promise(resolve=>setImmediate(resolve));
  assert.equal(ctx[kind+'Data'],null);assert.equal(ctx[kind+'Index'],-1);
  assert.equal(ctx.activeLayer,'temp');assert.equal(ctx.currentData,original);assert.equal(ctx.commits.length,0);
  assert.equal(ctx.alerts,1);assert.equal(ctx.extraResources.has(ctx.extraKey(0,kind)),false);
 }
 // Arrivo tardivo dopo cambio di catalogo: non sporca la nuova cache e non avvisa.
 const late=fixture();let release;late.requestPreparedStep=()=>new Promise(resolve=>{release=resolve;});
 const pending=late.loadStep(1);await Promise.resolve();
 late.catalog=[nextRow];late.loadingToken++;late.stepResources.clear();late.currentIndex=0;
 release(payload(nextRow));await pending;
 assert.equal(late.stepResources.has(1),false);assert.equal(late.notices.length,0);
 console.log('PASS rollover: griglie, temporali, quota, cache e risposte tardive');
})().catch(error=>{console.error(error);process.exitCode=1;});
})();
