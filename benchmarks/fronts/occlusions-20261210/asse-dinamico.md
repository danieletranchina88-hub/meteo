# Verifica offline: asse dinamico non guidato dalla carta DWD

Rilevamento sull'intero dominio nativo di due run allo stesso orario. La carta DWD entra **solo** nel punteggio. Campo: asse del minimo di pressione dopo smoothing 35 km, entro 700 km da una bassa chiusa, valle bilaterale ≥0,35 hPa a ±80 km, rotazione ciclonica tangenziale ≥2 m/s a 925 hPa validi, tratti connessi ≥200 km. Presidio termico: contrasto assoluto di θw 850 ≥1 K a ±80 km, mascherato, più avvolgimento di ≥35° entro la stessa bassa (tutto entro 700 km, un punto entro 220 km). Parametri esplorativi, non regola di produzione. La letteratura distingue lingue calde e fronti con contrasto superficiale ormai debole: il presidio qui è una prova informativa, non un requisito fisico universale.

Prima del presidio termico e del test di avvolgimento, 7/6 linee dinamiche; l'occlusione orientale nord si avvicina al 41,8/31,6% di sovrapposizione reciproca entro 100 km, **inferiore** al 60%. Avvolgimento da solo riduce a 15,2/13,9%; con tutti i presidi, zero corrispondenze (zero archi nel primo run, un arco nel secondo non associato a nessuna linea DWD; massimo 5,5% al freddo nordico). Il candidato dinamico da solo produce molte linee senza riscontro: non togliere il presidio e non pubblicare. Nessuna validazione indipendente o correzione in sito. L'evidenza mostra che anche in presenza del segnale sulle sezioni di riferimento resta un problema di continuità e curvatura della linea ricostruita.

```
2026120818 pressure 1092 15 8 {'north_occlusion': 0, 'north_cold': 0.036, 'north_sea_occlusion': 0.308, 'atlantic_cold': 0, 'baltic_cold': 0, 'east_south_occlusion': 0, 'east_north_occlusion': 0.418, 'far_east_cold': 0} {'north_occlusion': 0, 'north_cold': 0, 'north_sea_occlusion': 0, 'atlantic_cold': 0, 'baltic_cold': 0, 'east_south_occlusion': 0, 'east_north_occlusion': 0.152, 'far_east_cold': 0}
2026120818 wind 505 7 3 {'north_occlusion': 0, 'north_cold': 0.036, 'north_sea_occlusion': 0.308, 'atlantic_cold': 0, 'baltic_cold': 0, 'east_south_occlusion': 0, 'east_north_occlusion': 0.418, 'far_east_cold': 0} {'north_occlusion': 0, 'north_cold': 0, 'north_sea_occlusion': 0, 'atlantic_cold': 0, 'baltic_cold': 0, 'east_south_occlusion': 0, 'east_north_occlusion': 0.152, 'far_east_cold': 0}
2026120818 thermal 168 1 0 {'north_occlusion': 0, 'north_cold': 0.036, 'north_sea_occlusion': 0, 'atlantic_cold': 0, 'baltic_cold': 0, 'east_south_occlusion': 0, 'east_north_occlusion': 0, 'far_east_cold': 0} {'north_occlusion': 0, 'north_cold': 0, 'north_sea_occlusion': 0, 'atlantic_cold': 0, 'baltic_cold': 0, 'east_south_occlusion': 0, 'east_north_occlusion': 0, 'far_east_cold': 0}
2026120900 pressure 1033 14 11 {'north_occlusion': 0.308, 'north_cold': 0.145, 'north_sea_occlusion': 0, 'atlantic_cold': 0, 'baltic_cold': 0, 'east_south_occlusion': 0, 'east_north_occlusion': 0.316, 'far_east_cold': 0} {'north_occlusion': 0.308, 'north_cold': 0.145, 'north_sea_occlusion': 0, 'atlantic_cold': 0, 'baltic_cold': 0, 'east_south_occlusion': 0, 'east_north_occlusion': 0.139, 'far_east_cold': 0}
2026120900 wind 442 6 4 {'north_occlusion': 0.308, 'north_cold': 0.145, 'north_sea_occlusion': 0, 'atlantic_cold': 0, 'baltic_cold': 0, 'east_south_occlusion': 0, 'east_north_occlusion': 0.316, 'far_east_cold': 0} {'north_occlusion': 0.308, 'north_cold': 0.145, 'north_sea_occlusion': 0, 'atlantic_cold': 0, 'baltic_cold': 0, 'east_south_occlusion': 0, 'east_north_occlusion': 0.139, 'far_east_cold': 0}
2026120900 thermal 145 1 1 {'north_occlusion': 0, 'north_cold': 0.055, 'north_sea_occlusion': 0, 'atlantic_cold': 0, 'baltic_cold': 0, 'east_south_occlusion': 0, 'east_north_occlusion': 0, 'far_east_cold': 0} {'north_occlusion': 0, 'north_cold': 0.055, 'north_sea_occlusion': 0, 'atlantic_cold': 0, 'baltic_cold': 0, 'east_south_occlusion': 0, 'east_north_occlusion': 0, 'far_east_cold': 0}

```

```python
ref={"source":"https://opendata.dwd.de/weather/charts/analysis/Z__C_EDZW_20261209014639_tka01%2Cana_bwkman_dwdna_O_000000_000000_202612090000_WV12SW.png","sha256":"92fd31e4ba761db730ead4392202d1f6fff10eb94bdfbffb9b6ac76675f95688","projection":{"x0":890.3,"y0":-195.7774,"scale":2105.5284,"lon0":10,"width":1400},"picks":[["north_occlusion","occluded",[[857,119],[857,144],[855,166],[850,186],[841,205]]],["north_cold","cold",[[841,205],[827,223],[810,238],[790,251],[770,258],[745,266],[717,270],[693,269],[669,265]]],["north_sea_occlusion","occluded",[[816,282],[822,301],[827,325],[829,351],[829,373],[825,393],[820,418],[813,444],[814,464]]],["north_sea_warm","warm",[[814,464],[815,481],[813,500],[808,520],[800,538],[788,557],[772,573],[751,588],[728,599],[706,608],[680,614]]],["atlantic_warm","warm",[[462,237],[490,251],[519,273],[546,297],[573,329],[599,363],[625,393],[654,422],[677,443],[699,456]]],["atlantic_cold","cold",[[699,456],[720,467],[741,475],[759,477],[773,472],[789,465],[803,452],[815,435]]],["baltic_warm","warm",[[863,419],[868,440],[874,465],[883,489],[894,513],[906,535],[922,558],[939,575],[955,592]]],["baltic_cold","cold",[[955,592],[978,612],[1003,633],[1025,646],[1049,655],[1075,661],[1099,663],[1122,662],[1143,658],[1164,650],[1180,636],[1191,618]]],["east_south_occlusion","occluded",[[1191,618],[1199,599],[1205,579],[1209,558],[1208,535],[1204,514],[1197,491],[1187,470],[1176,452]]],["east_north_occlusion","occluded",[[1112,304],[1115,279],[1121,262],[1130,254],[1140,251],[1152,256],[1161,267],[1170,286],[1175,307],[1176,328],[1174,348],[1170,368],[1166,389],[1166,411],[1169,432],[1176,452]]],["far_east_cold","cold",[[1286,19],[1290,45],[1292,67],[1287,86],[1277,108],[1263,127],[1248,143],[1229,158],[1206,174],[1184,187],[1167,195]]]]}
import numpy as np,pickle,json,math,front_engine as fe,front_occlusion as fo,front_benchmark as b
import front_analysis_v12 as av
from scipy.interpolate import RegularGridInterpolator
from front_locator import grid_metrics,smooth_km
for run,hrs in [('2026120818',[6]),('2026120900',[0])]:
 with open(run+'.pkl','rb') as f: grid,_,ds,_=pickle.load(f)
 g=ds.get
 z=av.IconSynopticFrontAnalyzer(ds['t850'],ds['q850'],ds['u850'],ds['v850'],ds['h'],pressure_path=g('pmsl'),lower_temperature_path=g('t925'),lower_humidity_path=g('q925'),lower_u_wind_path=g('u925'),lower_v_wind_path=g('v925'),surface_u_wind_path=g('u10'),surface_v_wind_path=g('v10'),surface_pressure_path=g('ps'),downsample=1,use_threshold_climatology=False)
 mg=grid_metrics(z.longitudes,z.latitudes)
 labs=[]
 for name,k,picks in ref['picks']:
  if k not in ('occluded','cold'): continue
  pp=ref['projection']; pix=np.array(picks)-[pp['x0'],pp['y0']]
  xy=np.c_[pp['lon0']+np.rad2deg(np.arctan2(pix[:,0],pix[:,1])),90-2*np.rad2deg(np.arctan(np.hypot(*pix.T)/pp['scale']))];labs.append((name,k,xy))
 for h in hrs:
  p=z._pressure_hpa(h); fields=[]
  for lv in (850,925):
   raw=np.where(z._level_valid_mask(h,lv*100.),z._theta_w(h,lv),np.nan)
   sm=smooth_km(raw,30.,mg); sm[~np.isfinite(raw)]=np.nan
   fields.append(sm)
  fields.append(p)
  fs=[RegularGridInterpolator((z.latitudes,z.longitudes),x,bounds_error=False,fill_value=np.nan) for x in fields]


  def interp(a): return RegularGridInterpolator((z.latitudes,z.longitudes),a,bounds_error=False,fill_value=np.nan)
  sp=smooth_km(p,35.,mg)
  pts=fe.ridge_points(1100.-sp,z.longitudes,z.latitudes,metrics=mg,suppression_km=16)
  lon,lat=pts['lon'],pts['lat']; te,tn=pts['tangentEast'],pts['tangentNorth']
  lon_km=np.cos(np.deg2rad(lat))*111.32
  def at(d):return np.c_[lat+te*d/111.32,lon-tn*d/lon_km]
  pl,pc,pr=[interp(p)(at(d)) for d in (80,0,-80)]
  good=z._level_valid_mask(h,92500.)
  uu,vv=(interp(np.where(good,z._field(n,h),np.nan)) for n in ('u925','v925'))
  d=(uu(at(-80))-uu(at(80)))*te+(vv(at(-80))-vv(at(80)))*tn
  g=interp(fields[0]); thermal=np.abs(g(at(80))-g(at(-80)))
  lows=fo.find_low_centers(p,z.longitudes,z.latitudes)
  near=np.min([fo._haversine_km(l['lon'],l['lat'],lon,lat) for l in lows],axis=0)<700.
  pmin=np.minimum(pl,pr)-pc
  wet=thermal>=1.; pressure=pmin>=.35; wind=d>=2.
  def safe(g):
   return {k:x[g] if isinstance(x,np.ndarray) and x.ndim==1 and len(x)==len(g) else x for k,x in pts.items()}
  def lengths(c):
   return np.hypot(np.diff(c[:,0])*111.32*np.cos(np.deg2rad((c[:-1,1]+c[1:,1])/2)),np.diff(c[:,1])*111.32).sum()
  def wrap(c):
   for l in lows:
    dist=fo._haversine_km(l['lon'],l['lat'],c[:,0],c[:,1])
    if np.min(dist)<220 and np.max(dist)<700:
     th=np.unwrap(np.arctan2(c[:,1]-l['lat'],(c[:,0]-l['lon'])*np.cos(np.deg2rad(l['lat']))))
     if abs(np.rad2deg(th[-1]-th[0]))>=35: return True
   return False
  for stage,mask in [('pressure',near&pressure),('wind',near&pressure&wind),('thermal',near&pressure&wind&wet)]:
   lines=fe.link_ridge_points(safe(mask))
   lines=[l for l in lines if lengths(l)>=200.]
   final=[c for c in lines if wrap(c)]
   def matches(xs):
    return {nm:round(max([0]+[b.line_match_score(c,v,100.) for c in xs]),3) for nm,k,v in labs}
   print(run,stage,int(mask.sum()),len(lines),len(final),matches(lines),matches(final))
 z.close()

```
