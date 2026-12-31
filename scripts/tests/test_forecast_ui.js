'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {ResourceCache, FrameCache} = require('../../forecast-cache.js');
const html = fs.readFileSync(path.join(__dirname,'../../mappe.html'),'utf8');
function implementation(name) {
  const re = new RegExp('      (?:async )?function '+name+'\\(');
  const start = html.search(re); assert(start >= 0, name);
  return html.slice(start,html.indexOf('\n      }',start)+8);
}
function deferred() { let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject}; }
async function test(name,fn) {await fn();console.log('PASS '+name);}
(async()=>{
 await test('deduplicates prefetch and foreground requests',async()=>{
  const cache=new ResourceCache(), gate=deferred();let requests=0;
  const loader=()=>{requests++;return gate.promise;};
  const a=cache.load('h1',loader),b=cache.load('h1',loader);assert.equal(a,b);
  gate.resolve({temperature:22});await a;assert.equal(requests,1);
  assert.equal((await cache.load('h1',loader)).temperature,22);assert.equal(requests,1);
 });
 await test('failed request can retry without a poisoned promise',async()=>{
  const cache=new ResourceCache();await assert.rejects(cache.load('a',()=>Promise.reject(Error('offline'))));
  assert.equal(await cache.load('a',()=>23),23);
 });
 await test('late response from previous run cannot repopulate the new cache',async()=>{
  const cache=new ResourceCache(),gate=deferred();const a=cache.load('0',()=>gate.promise);
  await Promise.resolve();cache.clear();await cache.load('0',()=>99);gate.resolve(12);await a;
  assert.equal(cache.get('0'),99);
 });
 await test('bounded LRU keeps recent frames and accounts for replacements',()=>{
  const cache=new FrameCache(12);const frame=()=>({pixels:new Uint8ClampedArray(4)});
  cache.set('a',frame());cache.set('b',frame());cache.set('c',frame());cache.get('a');cache.set('d',frame());
  assert.equal(cache.has('b'),false);assert.equal(cache.bytes,12);cache.set('d',frame());assert.equal(cache.bytes,12);
  cache.clear();assert.equal(cache.bytes,0);
 });
 await test('fast scrubbing commits only the newest response and matching hour',async()=>{
  const first=deferred(),second=deferred(),commits=[];
  const context={catalog:[{},{}],loadingToken:0,currentData:{},currentIndex:0,weatherView:'forecast',activeModel:'icon2i',frontFrameStep:null,
    modelSwitchInFlight:false,explicitLoadInFlight:false,rasterPublishToken:0,stepReady:()=>false,rasterRenderToken:0,pendingRasterCallback:null,lastRasterSignature:"",console,document:{getElementById:()=>({})},
    activeExtraKind:()=>null,fetchStep:i=>i===0?first.promise:second.promise,
    ui:{slider:{}},showParticles:false,renderWeather:(_,done)=>done(),
    updateTimeUi:()=>commits.push(context.currentIndex),toast:()=>{},showLoading:()=>{},hideLoading:()=>{}};
  for(const name of ['updateLayerUi','updateBulletinUi','updateLegend','updateIsobars','updateMapPresentation','requestVectorRender','refreshSelectedPoint','prefetchWholeRun','updateBufferUi','scheduleFrameWarmup'])context[name]=()=>{};
  vm.createContext(context);vm.runInContext(implementation('loadStep'),context);
  const a=context.loadStep(0),b=context.loadStep(1);second.resolve({temp:2});await b;first.resolve({temp:1});await a;
  assert.deepEqual(commits,[1]);assert.equal(context.currentData.temp,2);
 });
 await test('changing field while an hour downloads discards the obsolete request',async()=>{
  const gate=deferred();let kind=null,commits=0;
  const ctx={catalog:[{}],modelSwitchInFlight:false,loadingToken:0,currentData:{temp:1},currentIndex:0,weatherView:'forecast',console,
    rasterPublishToken:0,stepReady:()=>false,rasterRenderToken:0,pendingRasterCallback:null,lastRasterSignature:'',document:{getElementById:()=>({})},activeExtraKind:()=>kind,fetchStep:()=>gate.promise,
    hideLoading:()=>{},toast:()=>{},renderWeather:()=>commits++};
  vm.createContext(ctx);vm.runInContext(implementation('loadStep'),ctx);
  const a=ctx.loadStep(0);kind='upper';gate.resolve({temp:99});await a;
  assert.equal(commits,0);assert.equal(ctx.currentData.temp,1);
 });
 await test('un link che cambia campo mantiene il commit dell’ora realmente disegnata',async()=>{
  let ready;const visible={meta:{validTime:'2026-12-05T18:00:00Z'}};
  const ctx={catalog:[{}],modelSwitchInFlight:false,loadingToken:0,currentData:{},currentIndex:0,weatherView:'forecast',console,
    rasterPublishToken:0,stepReady:()=>true,rasterRenderToken:0,pendingRasterCallback:null,lastRasterSignature:'',
    activeExtraKind:()=>null,fetchStep:async()=>visible,activeModel:'icon2i',ui:{slider:{}},showParticles:false,
    hideLoading:()=>{},toast:assert.fail,renderWeather:(_warm,cb)=>{ready=cb}};
  const shown=[];
  for(const name of ['updateLayerUi','updateBulletinUi','updateLegend','updateIsobars','updateMapPresentation',
    'requestVectorRender','refreshSelectedPoint','prefetchWholeRun','updateBufferUi','scheduleFrameWarmup'])ctx[name]=()=>{};
  ctx.updateTimeUi=()=>shown.push(ctx.currentData.meta.validTime);
  vm.createContext(ctx);vm.runInContext(implementation('loadStep'),ctx);
  assert.equal(await ctx.loadStep(0),true);
  ctx.loadingToken++; // il link imposta un altro campo, non un'altra scadenza
  ready();
  assert.deepEqual(shown,[visible.meta.validTime]);
  ctx.currentData={meta:{validTime:'2026-12-05T19:00:00Z'}};
  ready();
  assert.deepEqual(shown,[visible.meta.validTime],'non riscrive l’ora di una griglia superata');
 });
 await test('senza dati 925 la barra oraria avanza senza conservare il raster precedente',async()=>{
  const ctx={catalog:[{},{}],loadingToken:0,currentData:{},currentIndex:0,activeLayer:'conv925',activeModel:'icon2i',frontFrameStep:null,
    weatherView:'forecast',mapLoaded:true,upperData:{},upperIndex:0,console,
    modelSwitchInFlight:false,explicitLoadInFlight:false,rasterPublishToken:0,rasterRenderToken:0,pendingRasterCallback:null,
    lastRasterSignature:'conv925:ora0',pendingRenderReady:null,stepReady:()=>false,
    document:{getElementById:()=>({})},activeExtraKind:()=>'upper',fetchStep:async()=>({meta:{}}),
    fetchExtra:async()=>{throw Error('upper non disponibile');},
    hideLoading:()=>{},toast:assert.fail,showParticles:false,ui:{slider:{}},
    activeLayerInfo:()=>({}),usesUpperData:()=>true,usesStormData:()=>false,usesProbData:()=>false,
    usesProfileData:()=>false,upperLevelData:()=>null,upperFieldArray:()=>null,annullaDissolvenza:()=>{},
    map:{getSource:()=>({}),setLayoutProperty:(_layer,_property,value)=>{ctx.rasterVisibility=value;}}};
  for(const name of ['updateTimeUi','updateLayerUi','updateBulletinUi','updateLegend','updateIsobars',
    'updateMapPresentation','requestVectorRender','refreshSelectedPoint','prefetchWholeRun',
    'updateBufferUi','scheduleFrameWarmup'])ctx[name]=()=>{};
  vm.createContext(ctx);
  for (const fn of ['isDiagnostic925','loadStep','commitRenderReady','renderWeather']) {
    vm.runInContext(implementation(fn),ctx);
  }
  assert.equal(await ctx.loadStep(1),true);
  assert.equal(ctx.currentIndex,1);
  assert.equal(ctx.upperData,null);
  assert.equal(ctx.rasterVisibility,'none');
  assert.equal(ctx.lastRasterSignature,'');
 });
 // Il commit del passo -- etichette del run, legenda, isobare, avvio del
 // prefetch -- appartiene al PASSO, non al raster che lo ha chiesto. Era
 // invece appeso a pendingRasterCallback, che ogni nuova richiesta di disegno
 // sovrascrive: bastava un secondo renderWeather prima che il primo tornasse
 // dal worker perche' il commit sparisse per sempre. Con le tessere del
 // terreno che ora arrivano subito e chiedono un ridisegno, quel secondo
 // renderWeather e' la norma, e il sito restava fermo a "In attesa dei dati"
 // con la legenda vuota. Misurato sulla build pubblicata: run "In attesa dei
 // dati", validita' "--", legenda vuota; con la correzione, "gio 17 set ·
 // 08:00", "+6 h" e la legenda completa.
 await test('il commit del passo sopravvive a un secondo disegno che lo supera',()=>{
  const ctx={pendingRenderReady:null,activeModel:'icon2i',frontFrameStep:null};
  vm.createContext(ctx);
  vm.runInContext(implementation('commitRenderReady'),ctx);
  let commits=0;
  // Primo disegno: deposita il commit.
  ctx.pendingRenderReady=()=>commits++;
  // Secondo disegno che lo supera: con il difetto la callback veniva
  // sostituita, e il commit non veniva mai eseguito. Qui nessuno la tocca.
  ctx.commitRenderReady();
  assert.equal(commits,1,'il commit del passo non e\' stato eseguito');
  // Una volta sola: un ridisegno successivo non deve rifare il commit.
  ctx.commitRenderReady();
  assert.equal(commits,1,'il commit del passo e\' stato eseguito due volte');
 });

 // La stessa invariante sul sorgente: renderWeather deve depositare il commit
 // PRIMA di qualunque uscita anticipata, altrimenti un disegno saltato per una
 // guardia lo perde comunque.
 await test('fronti solo ICON-EU: la scadenza a schermo non eredita dati, stato o run dal passo precedente',()=>{
  const ready=[],run='2026-12-04T00:00:00Z',h0='2026-12-04T03:00:00Z',h1='2026-12-04T06:00:00Z';
  const step = (h, state='fronts-detected') => ({meta:{
    runTime:run,validTime:h,frontRunTime:run,frontValidTime:h,frontSource:'ICON-EU',
    frontMethod:'icon2i-resolved-warm-edge-v22',frontAnalysisStatus:state},
    fronts:{type:'FeatureCollection',features:state==='no-robust-fronts'?[]:[
      {type:'Feature',geometry:{type:'LineString',coordinates:[[10,42],[11,43]]}}]}});
  const old=step(h0),empty=step(h1,'no-robust-fronts');
  const ctx={activeModel:'icon2i',currentData:old,currentIndex:0,watchStep:empty,
    catalog:[{runTime:run,validTime:h0,hasFronts:true},{runTime:run,validTime:h1,hasFronts:true}],
    frontFrameStep:old,frontLinkIndex:-1,frontProductCache:new WeakMap(),showFronts:true,weatherView:'forecast',
    pendingRenderReady:null,requestVectorRender:()=>ready.push('vector'),refreshSelectedPoint:()=>ready.push('point'),updateLayerUi:()=>{},toast:()=>{},programmaLink:()=>{}};
  vm.createContext(ctx);
  for(const name of ['frontProduct','checkFrontProduct','frontsAvailable','frontsFrameReady','frontsVisible','commitRenderReady','drawFrontsCanvas','attivaFrontiDaLink','frontQcPath']) vm.runInContext(implementation(name),ctx);
  assert.equal(ctx.frontsVisible(),false,'un vecchio prodotto non deve comparire su ICON-2I');
  assert.match(ctx.frontProduct(old,'icon2i',ctx.catalog[0]).message,/Solo su ICON-EU/);
  ctx.activeModel='iconeu';
  assert.equal(ctx.frontsVisible(),true);
  ctx.currentData=empty;ctx.currentIndex=1;
  assert.equal(ctx.frontsAvailable(),true,'zero fronti è un esito valido');
  assert.equal(ctx.frontsVisible(),false,'il nuovo overlay aspetta il commit della carta');
  ctx.commitRenderReady();
  assert.equal(ctx.frontsVisible(),true);
  assert.deepEqual(ready,['vector','point']);
  const check=(data,row=ctx.catalog[1])=>ctx.frontProduct(data,'iconeu',row).available;
  assert.equal(check({meta:{...empty.meta,frontValidTime:h0}, fronts:empty.fronts}),false);
  assert.equal(check({meta:{...empty.meta,frontRunTime:'2026-12-03T12:00:00Z'}, fronts:empty.fronts}),false);
  assert.equal(check({meta:{...empty.meta,frontSource:'ICON-2I'}, fronts:empty.fronts}),false);
  assert.equal(check({meta:{...empty.meta,frontAnalysisStatus:'unavailable'}, fronts:empty.fronts}),false);
  assert.equal(check({meta:{...empty.meta,frontAnalysisStatus:'fronts-detected'}, fronts:empty.fronts}),false);
  assert.equal(check(empty,{...ctx.catalog[1],hasFronts:false}),false);
  const late={...ctx.catalog[1],hasFronts:false,leadHours:81,frontMaxLeadHours:78};
  assert.match(ctx.checkFrontProduct(null,'iconeu',late).message,/fino a \+78 h/);
  assert.match(ctx.checkFrontProduct(null,'iconeu',{...late,leadHours:78}).message,/non disponibili/);
  assert.match(ctx.checkFrontProduct(null,'iconeu',{...late,frontMaxLeadHours:null}).message,/non disponibili/);
  ctx.showFronts=false;ctx.frontLinkIndex=1;ctx.frontFrameStep=old;
  assert.equal(ctx.attivaFrontiDaLink(),false,'il link non attiva il passo precedente');
  ctx.commitRenderReady();
  assert.equal(ctx.frontsVisible(),true,'il link attiva solo la scadenza richiesta');
  assert.equal(ctx.frontLinkIndex,-1);
  assert.equal(ctx.frontQcPath({frontQcFile:'runs/2026120400/front_qc.json'}),'runs/2026120400/front_qc.json');
  assert.equal(ctx.frontQcPath({frontQcFile:'../front_qc.json'}),null);
  assert.equal(ctx.frontQcPath({frontQcFile:'front_qc.json'}),null);
  ctx.weatherView='satellite';
  assert.equal(ctx.frontsVisible(),false);
  ctx.map={getTerrain:assert.fail};
  ctx.drawFrontsCanvas(); // nessuna geometria richiesta in vista osservata.
 });

 await test('occlusioni e moto mostrano solo informazione sostenuta',()=>{
  const ctx={FRONT_TYPE_NAMES:{cold:'freddo',warm:'caldo',stationary:'stazionario',uncertain:'incerto'}};
  vm.createContext(ctx);
  for(const name of ['frontTypeLabel','frontMotionLabel','compassDirection','formatValue']) vm.runInContext(implementation(name),ctx);
  assert.equal(ctx.frontTypeLabel('occluded',{occlusion:{subtype:'cold-type'}}),'occluso di tipo freddo');
  assert.equal(ctx.frontTypeLabel('occluded',{occlusion:{subtype:'warm-type'}}),'occluso di tipo caldo');
  assert.equal(ctx.frontTypeLabel('occluded',{occlusion:{subtype:'undetermined'}}),'occluso (sottotipo indeterminato)');
  assert.equal(ctx.frontTypeLabel('occluded',{}),'occluso (sottotipo indeterminato)');
  for (const tipo of ['cold','warm','stationary','uncertain']) assert.equal(ctx.frontTypeLabel(tipo,{}),ctx.FRONT_TYPE_NAMES[tipo]);
  const moving={consensusMotionKmh:-18,motionBearingDeg:45,classificationCertainty:.72};
  assert.equal(ctx.frontMotionLabel(moving,'cold'),'traccia verso NE · 18 km/h trasversali');
  assert.match(ctx.frontMotionLabel({...moving,motionBearingDeg:360},'warm'),/traccia verso N ·/);
  assert.match(ctx.frontMotionLabel({...moving,consensusMotionKmh:1},'stationary'),/trasversale debole/);
  for (const props of [{...moving,motionBearingDeg:null},{...moving,consensusMotionKmh:null,motionKmh:17},
    {...moving,classificationCertainty:.38},{...moving,interpolated:true},{...moving,windMotionConflict:true}]) {
    assert.equal(ctx.frontMotionLabel(props,'cold'),'moto indeterminato');
  }
  assert.equal(ctx.frontMotionLabel(moving,'uncertain'),'moto indeterminato');
  assert.equal(ctx.frontMotionLabel(moving,'occluded'),'moto indeterminato','non usare la velocità normale per l’occlusione');
  const occlusion={motion:{bearingDeg:45,speedKmh:18,method:'wrapped-triple-confirmed'}};
  assert.equal(ctx.frontMotionLabel({occlusion},'occluded'),'occlusione verso NE · 18 km/h');
  assert.equal(ctx.frontMotionLabel({occlusion:{motion:{...occlusion.motion,bearingDeg:null}}},'occluded'),'moto indeterminato');
 });

 await test('renderWeather deposita il commit prima delle uscite anticipate',()=>{
  const body=implementation('renderWeather');
  const store=body.indexOf('pendingRenderReady = onReady');
  assert.ok(store>=0,'renderWeather non deposita piu\' il commit del passo');
  assert.ok(store<body.indexOf('return;'),
   'il commit viene depositato dopo la prima uscita anticipata');
  assert.ok(!/if\s*\(\s*onReady\s*\)\s*onReady\(\)/.test(body),
   'renderWeather chiama ancora direttamente la callback di un singolo raster');
  assert.ok(/commitRenderReady\(\)/.test(body),
   'renderWeather non usa piu\' il commit condiviso');
  // I disegni anticipati non commettono niente: scaldano la cache mentre
  // currentData e' temporaneamente quello di un'altra scadenza.
  assert.ok(/if \(!prewarm && onReady\) pendingRenderReady = onReady;/.test(body),
   'anche un disegno anticipato deposita il commit di un altro passo');
 });

 await test('raster worker coalesces obsolete jobs instead of queuing every hour',()=>{
  const sent=[],context={rasterRenderToken:0,rasterWorkerSupported:true,rasterWorkerBusy:false,
    queuedRasterParams:null,rasterWorker:{postMessage:p=>sent.push(p)},pendingRasterCallback:null,
    rasterWorkerState:{terrainKey:''},rasterMessage:(p)=>p};
  vm.createContext(context);vm.runInContext(implementation('dispatchRasterFill'),context);
  context.dispatchRasterFill({hour:1},()=>{});context.dispatchRasterFill({hour:2},()=>{});context.dispatchRasterFill({hour:3},()=>{});
  assert.equal(sent.length,1);assert.equal(context.queuedRasterParams.hour,3);
 });
 // La sorgente canvas eviterebbe la codifica PNG, ma in MapLibre 5.24 non
 // carica la texture da un canvas fuori documento: misurato in Chromium,
 // "InvalidStateError: The source image could not be decoded" a ogni
 // aggiornamento e mappa nera. Il raster si pubblica come immagine, e ogni
 // pubblicazione deve annullare quella precedente: senza il contatore, due
 // codifiche in volo possono consegnare i fotogrammi in ordine invertito e
 // lasciare sulla mappa l'ora sbagliata.
 await test('il raster si pubblica come immagine e la pubblicazione vecchia viene annullata',async()=>{
  const aggiornamenti=[],revocati=[];
  const source={updateImage:o=>aggiornamenti.push(o.url)};
  const ctx={map:{getSource:()=>source},console,setTimeout:fn=>fn(),
   URL:{revokeObjectURL:u=>revocati.push(u)},
   modelRasterPending:false,rasterPublishToken:2,rasterObjectUrl:'',lastRasterSignature:'firma',
   preparaDissolvenza:()=>null,ricordaRaster:()=>{},avviaDissolvenza:()=>{}};
  vm.createContext(ctx);vm.runInContext(implementation('publishWeatherRaster'),ctx);
  const coords=[[0,1],[1,1],[1,0],[0,0]];
  ctx.publishWeatherRaster(coords,2,'blob:nuovo',true);
  ctx.publishWeatherRaster(coords,1,'blob:vecchio',true);
  assert.deepEqual(aggiornamenti,['blob:nuovo']);
  assert.deepEqual(revocati,['blob:vecchio']);
 });
 await test('generated decoder worker is self-contained, including derived fields',async()=>{
  const blobs=[];const Worker=function(){this.postMessage=()=>{};};
  const ctx={console,Worker,Blob:class {constructor(parts){blobs.push(parts.join(''));}},URL:{createObjectURL:()=>'',revokeObjectURL:()=>{}},
    dataWorker:null,dataWorkerFailed:false,dataRequestId:0,dataRequests:new Map(),location:{href:'https://test.example/'},
    FEELS_LIKE_METHOD:'heat-index-wind-chill-v1',BINARY_STEP_MAGIC:'MSB1',BINARY_STEP_NODATA:-32768};
  // URL must support both URL construction and blob helpers.
  ctx.URL=class extends URL{static createObjectURL(){return 'blob:test';}static revokeObjectURL(){}};
  vm.createContext(ctx);
  for(const fn of ['clamp','getGrid','fetchDecompressedResponse','decodeBinaryStep','saturationVapourHpa','wetBulbCelsius','deriveWetBulb','heatIndexCelsius','windChillCelsius','calculateFeelsLike','prepareData','requestPreparedStep'])vm.runInContext(implementation(fn),ctx);
  ctx.requestPreparedStep('step.bin.gz');assert.equal(blobs.length,1);
  const worker={self:{},console,Set,ArrayBuffer,Float32Array,Int16Array,DataView,TextDecoder};
  vm.createContext(worker);vm.runInContext(blobs[0],worker);
  const value=vm.runInContext('wetBulbCelsius(20,100,1013.25)',worker);assert(Math.abs(value-20)<.001);
 });
 await test('warm frames encode once and reuse the same PNG without publishing during prewarm',()=>{
  let computes=0,publishes=0,encodes=0;
  const png=new Blob(['raster']);
  const ctx={console,currentIndex:0,catalog:Array(3).fill({}),activeLayer:'temp',selectedLevel:'surface',activeModel:'icon2i',frontFrameStep:null,
    weatherView:'forecast',mapLoaded:true,showFusion:false,show3D:false,useNearestCell:false,
    currentData:{meta:{nx:2,ny:2,lo1:10,la1:40,dx:1,dy:1,validTime:'test'},temp:new Float32Array([10,20,30,40])},
    window:{devicePixelRatio:1},weatherFrameEpoch:0,lastRasterSignature:'',terrainCoverageStamp:0,rasterRenderToken:0,pendingRasterCallback:null,pendingRenderReady:null,
    weatherFrames:new FrameCache(1000000),stepResources:{generation:1},rasterPublishToken:0,
    encodeWeatherFrame:(pixels,w,h,prewarm,done)=>{assert(prewarm);assert.equal(pixels[0],17);encodes++;done(png);},
    URL:{createObjectURL:blob=>{assert.equal(blob,png);return 'blob:pronto';}},
    ImageData:class {constructor(p,w,h){this.data=p;}},isMobile:()=>false,
    RASTER_CONFIG:{padding:.2,maxDensityDesktop:1,pixelLimitDesktop:100},SNOW_STOPS:[],SNOW_WETBULB_SNOW:.5,SNOW_WETBULB_RAIN:1.5,
    activeLayerInfo:()=>({stops:[]}),usesUpperData:()=>false,usesStormData:()=>false,usesProbData:()=>false,usesProfileData:()=>false,
    elevationDownscalingActive:()=>false,getGrid:x=>x,applyWeatherPaint:()=>{},scheduleFrameWarmup:()=>{},
    publishWeatherRaster:()=>publishes++,map:{getSource:()=>({}),getBounds:()=>({getWest:()=>9,getEast:()=>12,getSouth:()=>38,getNorth:()=>41}),getPitch:()=>0,getContainer:()=>({clientWidth:10,clientHeight:10})}};
  ctx.dispatchRasterFill=ctx.dispatchWarmRaster=(p,done)=>{computes++;done(new Uint8ClampedArray(p.width*p.height*4).fill(17));};
  vm.createContext(ctx);
  vm.runInContext(implementation('commitRenderReady'),ctx);
  vm.runInContext(implementation('isDiagnostic925'),ctx);
  vm.runInContext(implementation('renderWeather'),ctx);
  ctx.renderWeather(true);assert.equal(computes,1);assert.equal(publishes,0);assert.equal(encodes,1);
  let commits=0;
  ctx.renderWeather(false,()=>commits++);assert.equal(computes,1);assert.equal(publishes,1);assert.equal(encodes,1);
  assert.equal(commits,1,'il disegno dalla cache non commette il passo');
 });
 await test('satellite view clears overlays and restores the chosen field and forecast hour',()=>{
  const classes=new Set();const element={hidden:true,setAttribute:()=>{}};const visibilita={};
  const ctx={console,weatherView:'forecast',mapLoaded:true,currentIndex:13,activeLayer:'wind',synopticChart:false,
    loadingToken:0,rasterRenderToken:0,pendingRasterCallback:null,forecastRestore:null,
    document:{getElementById:()=>element,body:{classList:{toggle:(c,v)=>{if(v)classes.add(c);else classes.delete(c);}}}},
    map:{setLayoutProperty:(id,k,value)=>{visibilita[id]=value;},getLayer:()=>({})},
    showParticles:false,showVectors:true,showIsobars:true,showIsotherms:false,showIsohypses:false,
    showFronts:true,showFusion:false,showStations:false,showTerrain:false,showSatellite:false,show3D:false,showGraticule:false,
    showLightning:true,showRadar:true,showLiveLightning:true,liveStrikes:[{},{}],cloudTimeSelected:123456,
    showVolumeClouds:true};
  let disattivazioniVolume=0;
  ctx.NubiVolumetriche={attiva:()=>{},disattiva:()=>{disattivazioniVolume++;}};
  for(const name of ['setPlaying','updateTerrain3D','updateSatelliteBase','updateSatelliteClouds','updateLightningLayer','updateSatelliteControlsVisibility','updateLayerUi','updateLegend','setDrawer','updateMapPresentation','updateIsobars','updateStationMarkers','renderWeather','requestVectorRender','updateTimeUi','updateBufferUi','scheduleFrameWarmup','stopStrikeAnimation'])ctx[name]=()=>{};
  // Entrando nella vista satellite il dominio percorribile deve allargarsi,
  // e va aggiornato QUANDO I FLAG SONO GIA' FERMI: showSatelliteClouds viene
  // acceso DOPO clearMeteorologicalLayers(), quindi una chiamata piu' in alto
  // leggerebbe lo stato a meta' strada e terrebbe la mappa stretta sul
  // dominio del modello -- misurato sulla pagina vera: minZoom restava 4,52
  // invece di scendere a 2,80, e l'Atlantico non si raggiungeva.
  const dominioVisto=[];
  ctx.aggiornaDominioNavigabile=()=>{dominioVisto.push(
    {vista:ctx.weatherView,nubi:ctx.showSatelliteClouds});};
  // Le canvas a tutto schermo cambiano densita' con la vista (in satellite ci
  // sono sopra solo i fulmini, e sul telefono quella densita' in meno vale
  // 43 millisecondi a fotogramma contro 17). Senza rimisurarle qui, la
  // densita' nuova non entra mai in vigore.
  const rimisurate=[];
  ctx.resizeCanvases=()=>{rimisurate.push(ctx.weatherView);};
  let chiusure=0;ctx.blitzDisconnect=()=>chiusure++;
  // I fulmini in diretta si accendono da soli entrando in satellite: il
  // comando parte da qui, non da un clic separato sul pannello.
  let connessioni=0,animazioni=0;
  ctx.blitzConnect=()=>connessioni++;ctx.startStrikeAnimation=()=>animazioni++;
  ctx.showLiveLightning=false;ctx.blitzRetryDelay=9999;
  ctx.clearMeteorologicalLayers=()=>{ctx.showVectors=false;ctx.showFronts=false;ctx.showIsobars=false;};
  vm.createContext(ctx);
  const source=fs.readFileSync(path.join(__dirname,'../../modern-ui.js'),'utf8');
  vm.runInContext(source.slice(source.indexOf('function setWeatherView'),source.indexOf('(function modernControls')),ctx);
  ctx.setWeatherView('satellite');
  assert.equal(dominioVisto.length,1,'entrando nel satellite il dominio percorribile non viene aggiornato');
  assert.deepEqual(dominioVisto[0],{vista:'satellite',nubi:true},
    'il dominio viene aggiornato prima che i flag siano fermi: la mappa resta stretta sul modello');
  assert.deepEqual(rimisurate,['satellite'],
    'entrando nel satellite le canvas non vengono rimisurate: la densita\' ridotta non entra in vigore');
  assert.equal(ctx.showVectors,false);assert.equal(ctx.showFronts,false);assert.equal(ctx.showSatelliteClouds,true);
  assert.equal(ctx.showLiveLightning,true,
    'entrando nel satellite i fulmini in diretta non si accendono da soli');
  assert.equal(connessioni,1,'entrando nel satellite non si avvia la connessione a Blitzortung');
  assert.equal(animazioni,1,'entrando nel satellite non si avvia lanimazione delle scariche');
  assert.equal(ctx.blitzRetryDelay,2000,'il ritardo di riconnessione non riparte da capo');
  ctx.setWeatherView('forecast');
  assert.equal(dominioVisto.length,2,'uscendo dal satellite il dominio percorribile non torna quello del modello');
  assert.deepEqual(dominioVisto[1],{vista:'forecast',nubi:false},
    'tornando alla previsione il dominio viene aggiornato con i flag ancora a meta\' strada');
  assert.deepEqual(rimisurate,['satellite','forecast'],
    'tornando alla previsione le canvas non tornano alla densita\' piena: il testo resterebbe sgranato');
  assert.equal(ctx.activeLayer,'wind');assert.equal(ctx.currentIndex,13);assert.equal(ctx.showVectors,true);assert.equal(ctx.showFronts,true);
  // I due livelli osservati vivono solo nella vista satellite, e l'ora scelta
  // con loro: rientrando nella previsione devono spegnersi e tornare in
  // diretta, altrimenti al giro dopo si riaprirebbe il satellite su
  // un'immagine vecchia che nessuno ha piu' chiesto.
  assert.equal(ctx.showSatelliteClouds,false,'le nubi restano accese in previsione');
  assert.equal(ctx.showLightning,false,'i fulmini restano accesi in previsione');
  assert.equal(ctx.cloudTimeSelected,0,"l'ora dell'osservato non torna in diretta");
  // Radar e fulmini in diretta hanno il comando SOLO nel pannello del
  // satellite: se restassero accesi tornando alla previsione, resterebbero
  // sulla mappa senza piu' alcun modo di spegnerli.
  assert.equal(ctx.showRadar,false,'il radar resta acceso in previsione');
  assert.equal(visibilita['radar-layer'],'none','il livello radar resta visibile in previsione');
  assert.equal(ctx.showLiveLightning,false,'la diretta resta accesa in previsione');
  assert.equal(ctx.liveStrikes.length,0,'le scariche restano in memoria');
  // Il ray marcher e' pesante: tornando alla previsione deve spegnersi
  // come gli altri livelli osservati, non restare acceso su una vista che
  // non lo mostra piu'.
  assert.equal(ctx.showVolumeClouds,false,'le nubi in volume restano accese in previsione');
  assert.equal(disattivazioniVolume,1,'NubiVolumetriche.disattiva non viene chiamata uscendo dal satellite');
  assert.equal(chiusure,1,'la connessione al flusso resta aperta senza nessuno che guardi');
 });

 await test('i comandi osservati stanno nel pannello del satellite e sono sovrapponibili',()=>{
  const html=fs.readFileSync(path.join(__dirname,'../../mappe.html'),'utf8');
  const markup=html.replace(/<script\b[^>]*>[\s\S]*?<\/script>/g,'');
  const pannello=markup.slice(markup.indexOf('id="satellite-status"'),
    markup.indexOf('</section>',markup.indexOf('id="satellite-status"')));
  // Erano sparsi nel cassetto dei campi previsti, dove accenderne uno faceva
  // uscire dalla vista satellite: il comando c'era ma non si poteva usare
  // insieme all'immagine.
  for(const nome of ['satimage','radar','livelightning','lightning','strikesound']) {
    assert(pannello.includes('data-toggle="'+nome+'"'),
      'il comando '+nome+' non e\' nel pannello del satellite');
    assert.equal(markup.split('data-toggle="'+nome+'"').length-1,1,
      'il comando '+nome+' compare piu\' volte: due interruttori per lo stesso livello');
  }
  // E nessuno dei tre deve piu' far uscire dalla vista quando lo si accende.
  const uscita=html.slice(html.indexOf('const SATELLITE_TOGGLES'),
    html.indexOf('function setToggle'));
  for(const nome of ['satimage','radar','lightning','livelightning','strikesound'])
    assert(uscita.includes('"'+nome+'"'),nome+' fa ancora uscire dalla vista satellite');
  // L'ordine dei livelli sulla mappa: il radar sopra le nubi e sopra i
  // fulmini da satellite, altrimenti la pioggia sparisce sotto la coltre.
  const nubi=html.indexOf('id: "satellite-clouds-layer"');
  const fulmini=html.indexOf('id: "satellite-lightning-layer"');
  const inchiostro=html.indexOf('id: "base-rivers-layer"');
  assert(nubi<fulmini && fulmini<inchiostro,
    'i fulmini da satellite non stanno piu\' sopra le nubi');
  assert(html.includes('firstLabelLayerId()'),
    'il radar non viene piu\' inserito prima del primo livello di inchiostro');
 });
 await test('il pannello dell\'osservato si richiude e si ricorda la scelta',()=>{
  // Aperto misura 327 px: su un telefono da 844 ne prende il quaranta per
  // cento, e della mappa resta una striscia. Chiuso scende sotto i settanta.
  // Qui si prova il comportamento, non l'aspetto: chi decide lo stato
  // iniziale, chi lo ricorda, e che cosa racconta la barra quando e' chiusa.
  function ambiente(larghezza, memoria) {
    const nodi = {};
    const fai = (id) => (nodi[id] = nodi[id] || {
      id, textContent: '', classi: new Set(), attributi: {},
      classList: {
        toggle(c, v) { if (v) nodi[id].classi.add(c); else nodi[id].classi.delete(c); },
        contains: (c) => nodi[id].classi.has(c)
      },
      setAttribute(k, v) { nodi[id].attributi[k] = v; }
    });
    const ctx = {
      console, MOBILE_BREAKPOINT: 960,
      window: { innerWidth: larghezza },
      document: { getElementById: (id) => fai(id) },
      localStorage: {
        dati: Object.assign({}, memoria),
        getItem(k) { return k in this.dati ? this.dati[k] : null; },
        setItem(k, v) { this.dati[k] = String(v); }
      },
      showSatelliteClouds: true, showRadar: false,
      showLiveLightning: false, showLightning: false,
      cloudProduct: 'geocolour',
      CLOUD_PRODUCTS: { geocolour: { name: 'GeoColour · reale di giorno, IR di notte' } }
    };
    vm.createContext(ctx);
    vm.runInContext(implementation('isMobile'), ctx);
    // Il blocco di stato sta fuori da una funzione: si estrae a parte.
    const stato = html.slice(html.indexOf('const SAT_PANNELLO_KEY'),
                             html.indexOf('      function setSatellitePannello'));
    vm.runInContext(stato, ctx);
    vm.runInContext(implementation('setSatellitePannello'), ctx);
    vm.runInContext(implementation('aggiornaRiassuntoSatellite'), ctx);
    // Le dichiarazioni con let non diventano proprieta' dell'oggetto globale
    // del contesto: il valore si legge valutando l'espressione, non
    // guardando ctx.
    return { ctx, nodi: fai, leggi: (e) => vm.runInContext(e, ctx) };
  }

  // Senza scelta memorizzata: chiuso sul telefono, aperto sul desktop.
  const tel = ambiente(390, {});
  assert.equal(tel.leggi('satellitePannelloAperto'), false,
    'sul telefono il pannello si apre da solo e ricopre la mappa');
  const desk = ambiente(1440, {});
  assert.equal(desk.leggi('satellitePannelloAperto'), true,
    'sul desktop il pannello parte chiuso, dove non dava fastidio a nessuno');

  // La scelta di chi guarda vince sul valore predefinito, su entrambi.
  assert.equal(ambiente(390, {'meteo.pannelloSatellite': '1'}).leggi('satellitePannelloAperto'), true,
    'chi ha aperto i comandi sul telefono se li ritrova chiusi');
  assert.equal(ambiente(1440, {'meteo.pannelloSatellite': '0'}).leggi('satellitePannelloAperto'), false,
    'chi ha chiuso i comandi sul desktop se li ritrova aperti');

  // Chiudere marca la sezione e lo dice alle tecnologie assistive: la
  // freccia e' l'unico invito ad aprire, e per chi non la vede aria-expanded
  // e' l'unico modo di sapere che c'e' qualcosa sotto.
  const a = ambiente(1440, {});
  a.ctx.setSatellitePannello(false, true);
  assert.equal(a.nodi('satellite-status').classList.contains('sat-chiuso'), true);
  assert.equal(a.nodi('satellite-fold').attributi['aria-expanded'], 'false');
  assert.equal(a.ctx.localStorage.dati['meteo.pannelloSatellite'], '0',
    'la scelta non viene memorizzata');
  a.ctx.setSatellitePannello(true, true);
  assert.equal(a.nodi('satellite-status').classList.contains('sat-chiuso'), false);
  assert.equal(a.nodi('satellite-fold').attributi['aria-expanded'], 'true');

  // Chi apre il pannello senza chiederlo -- il rientro nella vista -- non
  // deve sovrascrivere la scelta memorizzata.
  const b = ambiente(1440, {'meteo.pannelloSatellite': '0'});
  b.ctx.setSatellitePannello(b.leggi('satellitePannelloAperto'), false);
  assert.equal(b.ctx.localStorage.dati['meteo.pannelloSatellite'], '0',
    'rientrare nella vista riscrive la scelta di chi guarda');

  // Chiuso, la barra deve dire cosa resta acceso sotto, o chiuderla
  // vorrebbe dire perdere di vista quello che si sta guardando.
  const c = ambiente(390, {});
  c.ctx.showRadar = true; c.ctx.showLiveLightning = true;
  c.ctx.aggiornaRiassuntoSatellite();
  assert.equal(c.nodi('satellite-riassunto').textContent,
    'GeoColour · radar · fulmini in diretta',
    'il riassunto non elenca i livelli accesi');
  // Solo il nome del canale: la descrizione che lo segue non ci sta.
  assert.ok(!c.nodi('satellite-riassunto').textContent.includes('reale di giorno'));
  c.ctx.showSatelliteClouds = false; c.ctx.showRadar = false;
  c.ctx.showLiveLightning = false;
  c.ctx.aggiornaRiassuntoSatellite();
  assert.match(c.nodi('satellite-riassunto').textContent, /tocca per aprire/,
    'a pannello chiuso e livelli spenti la barra non dice piu\' nulla, e '
    + 'nessuno capisce che si puo\' riaprire');
 });

 await test('toccare un interruttore non richiude il pannello sotto le dita',()=>{
  // Il modo silenzioso in cui questa cosa si rompe: tutta l'intestazione e'
  // il bersaglio del tocco, e senza l'esclusione dei comandi ogni volta che
  // si accende il radar il pannello si chiuderebbe da solo.
  const gancio = html.slice(html.indexOf('(function pannelloOsservato()'),
                            html.indexOf('})();', html.indexOf('(function pannelloOsservato()')));
  assert.ok(gancio.length, 'manca il gancio del pannello');
  assert.match(gancio, /if \(event\.target\.closest\("#satellite-controls"\)\) return;/,
    'un tocco su un interruttore richiude il pannello');
  assert.match(gancio, /event\.stopPropagation\(\);/,
    'il tocco sulla freccia arriva anche alla riga e il pannello si riapre subito');
  // Selezionare l'ora non e' chiedere di chiudere.
  assert.match(gancio, /getSelection/,
    'selezionare del testo nella barra la richiude');
  // E il CSS deve davvero nascondere i comandi, non solo marcare la classe.
  const css = fs.readFileSync(path.join(__dirname,'../../modern-ui.css'),'utf8');
  assert.match(css, /\.sat-chiuso #satellite-controls \{ display: none !important; \}/,
    'la classe c\'e\' ma i comandi restano visibili');
  assert.match(css, /\.sat-chiuso #satellite-riassunto \{/,
    'il riassunto non compare a pannello chiuso');
 });

 await test('previsioni locali, comuni, scadenze e cache per ciclo',async()=>{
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

 });

 await test('meteogram links keep Palermo unless both coordinates are valid numbers',()=>{
  const home=fs.readFileSync(path.join(__dirname,'../../index.html'),'utf8');
  const start=home.indexOf('      function initializeCities()');
  const end=home.indexOf('      function updateFavorite()',start);
  assert(start>=0 && end>start);
  const initial={latitude:38.1157,longitude:13.3615,locationName:'Palermo'};
  const place={};
  const context=vm.createContext({URLSearchParams,latitudeInput:{},longitudeInput:{},$:()=>place});
  vm.runInContext(home.slice(start,end),context);
  for(const search of ['', '?lat=37.51', '?lon=15.08', '?lat=&lon=15.08',
    '?lat=37.51&lon=%20', '?lat=xxx&lon=15.08', '?lat=37.51&lon=Infinity']){
    context.location={search};context.state={...initial};context.initializeCities();
    assert.deepEqual(context.state,initial,search);
    assert.deepEqual([context.latitudeInput.value,context.longitudeInput.value,place.textContent],['38.1157','13.3615','Palermo'],search);
  }
  context.location={search:'?lat=37.5027&lon=15.0873&name=Catania'};
  context.state={...initial};context.initializeCities();
  assert.deepEqual([context.latitudeInput.value,context.longitudeInput.value,place.textContent],['37.5027','15.0873','Catania']);
 });

 await test('rain cards use local accumulation intervals, distinguish incomplete days and handle DST',()=>{
  const home=fs.readFileSync(path.join(__dirname,'../../index.html'),'utf8');
  function extract(start,end) {
    const from=home.indexOf(start), to=home.indexOf(end,from+1);
    assert.ok(from>=0 && to>from,start);
    return home.slice(from,to);
  }
  const days={};
  const context=vm.createContext({$:()=>days,weatherSymbol:()=>({label:'sereno',symbol:'☀',className:''})});
  vm.runInContext(extract('function finite(value)','function valueOrNull')+
    extract('function format(','function escapeHtml')+
    extract('function sum(values)','function renderSummary')+
    extract('const localDate =','let selectedHour')+
    extract('const dayName =','const shortDay')+
    extract('function representative(indices)','// La linea si interrompe'),context);
  function range(start,hours) {
    return Array.from({length:hours+1},(_,i)=>new Date(Date.parse(start)+i*3600000));
  }
  function card(key) {
    return days.innerHTML.split('<button').find(html=>html.includes('data-day="'+key+'"'));
  }
  function render(dates,steps) {
    context.dates=dates;
    context.groups=new Map();
    const local=new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Rome',year:'numeric',month:'2-digit',day:'2-digit'});
    dates.forEach((date,i)=>{
      const day=local.format(date);
      if(!context.groups.has(day)) context.groups.set(day,[]);
      context.groups.get(day).push(i);
    });
    context.renderDays({temperature2m:dates.map(()=>18),rainStep:steps});
  }
  const dates=range('2026-12-14T23:00:00Z',25);
  const steps=dates.map((_,i)=>i===0?99:i===24?10:i===25?2:0);
  render(dates,steps);
  assert.match(card('2026-12-15'),/aria-label="Pioggia 10[.,]0 mm"/);
  assert.match(card('2026-12-16'),/Pioggia parziale \(1 h\): 2[.,]0 mm/);
  assert.match(card('2026-12-16'),/parz\.<\/small>/);
  steps[7]=null;
  render(dates,steps);
  assert.match(card('2026-12-15'),/aria-label="Pioggia —"/);
  render(dates.filter((_,i)=>i!==7),steps.filter((_,i)=>i!==7));
  assert.match(card('2026-12-15'),/Pioggia parziale \(22 h\): 10[.,]0 mm/);
  render(dates.slice(12,25),dates.slice(12,25).map(()=>1));
  assert.match(card('2026-12-15'),/Pioggia parziale \(12 h\): 12[.,]0 mm/);
  assert.match(card('2026-12-16'),/aria-label="Pioggia —"/);

  for(const [key,start,hours] of [
    ['2026-03-29','2026-03-28T23:00:00Z',23],
    ['2026-10-25','2026-10-24T22:00:00Z',25]
  ]) {
    const localDay=range(start,hours);
    render(localDay,localDay.map(()=>1));
    assert.match(card(key),new RegExp('aria-label="Pioggia '+hours+'[.,]0 mm"'));
  }
 });

 await test('page IDs are unique and new runtime assets are deployed',()=>{
  for(const file of ['index.html','mappe.html','meteograms.html']) {
    const source=fs.readFileSync(path.join(__dirname,'../..',file),'utf8');
    const markup=source.replace(/<script\b[^>]*>[\s\S]*?<\/script>/g,'');
    const ids=[...markup.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);assert.equal(ids.length,new Set(ids).size,file);
  }
  const workflow=fs.readFileSync(path.join(__dirname,'../../.github/workflows/update_meteo.yml'),'utf8');
  for(const asset of ['forecast-cache.js','meteo-diagnostics.js','modern-ui.js','modern-ui.css','meteograms-ui.css'])assert(workflow.includes(asset),asset);
 });

 // Tests di rollover della home: eseguono le funzioni reali in un DOM minimo.
 {
 const home=fs.readFileSync(path.join(__dirname,"../../index.html"),"utf8");
const oldRun = "2026-12-30T12:00:00Z", newRun = "2026-12-31T00:00:00Z", thirdRun = "2026-12-31T12:00:00Z";
const manifest = (runTime, suffix="") => ({model:"ICON-2I",runTime,hours:[0,1,2],spacingDegrees:.2,
  domain:{south:33,north:49,west:3,east:22},
  tiles:[["p",12,14],["c",14.2,16],["r",10,11.8]].map(([file,west,east])=>({file:file+suffix+".json.gz",west,east,south:33,north:49}))});
const tile = (runTime,temperature=10) => ({runTime,times:[{validTime:runTime}],temperature});
function deferred(){let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b});return {promise,resolve,reject}}
function extract(from,to){const a=home.indexOf(from),b=home.indexOf(to,a+1);assert(a>=0&&b>a,from);return home.slice(a,b);}
function harness(fetcher) {
  const elements=new Map(),get=id=>{if(!elements.has(id))elements.set(id,{textContent:"",hidden:false,disabled:false,setAttribute(){},replaceChildren(){}});return elements.get(id)};
  const calls=[],commits=[],links=[{search:"?old"},{search:"?old"}];let csv;
  const ctx=vm.createContext({state:{manifest:manifest(oldRun),locationName:"Palermo",series:null,tile:null},
    contentNode:get("content"),statusNode:get("status"),latitudeInput:{value:38.1},longitudeInput:{value:13.3},
    document:{getElementById:get,querySelectorAll:()=>links,createElement:()=>({click(){}})},$:get,
    location:{hash:""},window:{},feedback(){},finite:v=>Number.isFinite(Number(v)),
    setStatus:(message,error)=>{get("status").textContent=message;get("status").error=error;get("status").hidden=false;},
    runLabel:r=>r,extractSeries:t=>({times:t.times,temperature2m:[t.temperature]}),format:String,at:()=>'10',
    renderAll:()=>{commits.push([ctx.state.locationName,ctx.state.manifest.runTime,ctx.state.tile.runTime,ctx.state.series.temperature2m[0]]);for(const l of links)l.search="?valid="+ctx.state.series.times[0].validTime;},
    fetchJsonResource:async url=>{const file=url.split("/").at(-1);calls.push(file);return fetcher(file,calls.length);},
    Blob,URL:{createObjectURL:blob=>{csv=blob;return "blob:test"},revokeObjectURL(){}},setTimeout(){}});
  vm.runInContext(extract("function selectTile(","function nearestIndex(")+
    (home.includes("function updateManifestUI(")?extract("function updateManifestUI(","let locationRequest = 0;"):"")+
    extract("let locationRequest = 0;","function updateNav("),ctx);
  const choose=(name,lon)=>{ctx.state.locationName=name;ctx.longitudeInput.value=lon;return ctx.loadLocation();};
  return {ctx,get,calls,commits,links,choose,csv:async()=>{get("download").onclick();return csv?.text()}};
}

 await test("matching tile is loaded once and cached; rollover refreshes index and retries new tile",async()=>{
   let fresh=false;
   const h=harness(file=>file==="catalog.json"?manifest(newRun,"2"):tile(fresh?newRun:oldRun,fresh?21:10));
   await h.choose("Palermo",13.3);await h.choose("Palermo",13.3);
   assert.deepEqual(h.calls,["p.json.gz"]);fresh=true;
   await h.choose("Catania",15.1);
   assert.deepEqual(h.calls,["p.json.gz","c.json.gz","catalog.json","c2.json.gz"]);
   assert.deepEqual(h.commits.at(-1),["Catania",newRun,newRun,21]);
   assert.equal(h.get("run-time").textContent,"Run "+newRun);
   assert.equal(h.get("forecast-range").textContent,"3 scadenze · +0 → +2 h");
   assert.equal(h.get("content").hidden,false);assert.equal(h.get("download").disabled,false);
   assert(h.links.every(x=>x.search.includes(newRun)));assert.match(await h.csv(),new RegExp(newRun));
   await h.choose("Catania",15.1);assert.equal(h.calls.length,4);
 });
 for(const [name,reply,expected] of [
   ["same index",()=>manifest(oldRun),2],["older index",()=>manifest("2026-12-30T00:00:00Z"),2],
   ["malformed index",()=>({...manifest(newRun),hours:[]}),2],
   ["outside new domain",()=>({...manifest(newRun),domain:{south:33,north:49,west:3,east:14}}),2],
   ["second mismatch",()=>manifest(newRun),3]
 ]) await test(name+" fails safely without a retry loop",async()=>{
   const h=harness((file,n)=>file==="catalog.json"?reply():tile(n===1?newRun:thirdRun));
   await h.choose("Catania",15.1);
   assert.equal(h.calls.length,expected);assert.equal(h.ctx.state.manifest.runTime,oldRun);
   assert.equal(h.ctx.state.series,null);assert.equal(h.ctx.state.tile,null);assert.equal(h.get("content").hidden,true);
   assert.equal(h.get("download").disabled,true);assert.equal(await h.csv(),undefined);
 });
 await test("ordinary network error and invalid run never refresh index",async()=>{
   for (const fetcher of [()=>{throw Error("offline")},()=>tile("bad")]){
     const h=harness(fetcher);await h.choose("Catania",15.1);assert.deepEqual(h.calls,["c.json.gz"]);
     assert.equal(h.get("content").hidden,true);
   }
 });
 await test("stale mismatch after selection changes cannot refresh or overwrite",async()=>{
   const gate=deferred(),h=harness(file=>file==="c.json.gz"?gate.promise:tile(oldRun));
   const a=h.choose("Catania",15.1);await h.choose("Palermo",13.3);
   gate.resolve(tile(newRun));await a;
   assert.deepEqual(h.calls,["c.json.gz","p.json.gz"]);assert.deepEqual(h.commits,[["Palermo",oldRun,oldRun,10]]);
 });
 await test("stale refreshed manifest cannot start a second tile request",async()=>{
   const gate=deferred(),started=deferred();
   const h=harness(file=>file==="catalog.json"?(started.resolve(),gate.promise):tile(file==="c.json.gz"?newRun:oldRun));
   const a=h.choose("Catania",15.1);await started.promise;await h.choose("Palermo",13.3);gate.resolve(manifest(newRun));await a;
   assert.deepEqual(h.calls,["c.json.gz","catalog.json","p.json.gz"]);assert.deepEqual(h.commits,[["Palermo",oldRun,oldRun,10]]);
 });
 await test("stale retry response preserves newer selection and its CSV/links",async()=>{
   const gate=deferred(),started=deferred();
   const h=harness(file=>file==="catalog.json"?manifest(newRun,"2"):file==="c2.json.gz"?(started.resolve(),gate.promise):tile(file==="c.json.gz"?newRun:oldRun));
   const a=h.choose("Catania",15.1);await started.promise;
   assert.equal(h.get("download").disabled,true);assert.equal(await h.csv(),undefined);
   await h.choose("Roma",11.1);gate.resolve(tile(newRun));await a;
   assert.deepEqual(h.commits,[["Roma",oldRun,oldRun,10]]);assert.equal(h.get("run-time").textContent,"Run "+oldRun);
   assert(h.links.every(x=>x.search.includes(oldRun)));assert.match(await h.csv(),new RegExp(oldRun));
 });

 }
})().catch(error=>{console.error(error);process.exitCode=1;});
