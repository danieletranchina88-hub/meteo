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
  for (const name of ['requestModelCatalog','closestModelStep','setModel','forecastDomain','extraKey']) vm.runInContext(fn(name),ctx);
  return ctx;
}
(async () => {
  const ctx = fixture();
  assert.equal(await ctx.setModel('iconeu'), true);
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
  assert.equal(failed.modelSwitchInFlight,false);
  const hostile = fixture();
  hostile.fetch = async () => ({ok:true,json:async()=>[row('06','../step.bin.gz')]});
  assert.equal(await hostile.setModel('iconeu'),false);
  assert.deepEqual(hostile.requests,[]);
  console.log('PASS model choice: time, pressure level, bounds, paths and failed switch');
})().catch(error => { console.error(error); process.exitCode = 1; });
