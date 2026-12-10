# Verifica aggiuntiva: pressione e rotazione del vento sullo stesso riferimento

Analisi oracolare, **non** rilevatore indipendente: stesse due inizializzazioni native, validità DWD del 9 dicembre 00 UTC. Include due occlusioni orientali, oltre a Mare del Nord, e confronta tre fronti freddi distinti (nordico, atlantico, baltico). Calcolo sezioni ogni ~20 km, fianchi ±80 km, 925 hPa mascherati sotto terra. Segno della rotazione ciclonica: velocità tangenziale lato destro meno sinistro, indipendente dal verso in cui è digitalizzata la linea. Curvatura positiva = media delle pressioni ai fianchi meno centro; un minimo trasversale bilaterale più stretto = min(fianchi) meno centro. Quota centrale ≤10 m è un sottoinsieme vicino al livello del mare, non una maschera marina.

- **Occlusione orientale nord**: 81 sezioni utilizzabili, 925 hPa rotazione mediana +10,81 / +11,28 m/s, curvatura +0,48/+0,50 hPa. Il criterio dimostrativo di valle ≥0,35 hPa e rotazione ≥2 m/s regge per 442 / 321 km contigui a 925 hPa, 141 km a 10 m in entrambi i run. Nessuna sezione con centro ≤10 m; le evidenze non escludono influenze orografiche.
- **Occlusione orientale sud**: a 925 hPa rotazione +10,42/+9,81 m/s (11 sezioni centrali ≤10 m: +8,37/+7,95 m/s); nessuna valle bilaterale concorde. **Mare del Nord**: 53 sezioni con segnali validi, rotazione +8,40/+8,83 m/s, curvatura positiva +0,29/+0,27 hPa, valle bilaterale mediana −0,24 hPa nei due run e nessuna sezione con entrambi i criteri. **Occlusione più a nord**: soltanto 3 sezioni in dominio; congiunzione contigua per 40/20 km, insufficiente per deduzioni generali.
- **Controlli freddi**: rotazione 925 mediana +4,00/+5,26 m/s (nordico), −3,44/−2,23 (atlantico), +0,92/+2,85 (baltico); nessun supporto congiunto contiguo a 925. Un riferimento freddo a est è fuori dominio. Buon indizio per assi da cercare all'orientale nord, ma non una regola per tutte le occlusioni. Non scambiare questa analisi sulle linee note con verifica di un rilevatore, né generalizzare da una sola analisi o eliminare la prova termodinamica.

## Output
Ogni riga: ciclo, riferimento, tipo, livello, statistiche su tutti i campioni validi e con centro ≤10 m. Tupla: N valido, [curvatura hPa, valle hPa, rotazione m/s, convergenza m/s, salto vettoriale m/s], N congiunto, km contigui. La durata spaziale di un singolo campione è 0 km.
```
2026120818 north_occlusion occluded 10m (3, [1.11, 1.02, 15.86, 11.95, 19.77], 3, 40) (3, [1.11, 1.02, 15.86, 11.95, 19.77], 3, 40)
2026120818 north_occlusion occluded 925 (3, [1.11, 1.02, 20.48, 14.28, 24.64], 3, 40) (3, [1.11, 1.02, 20.48, 14.28, 24.64], 3, 40)
2026120818 north_cold cold 10m (56, [0.16, -0.89, 2.5, 2.69, 3.6], 1, 0) (56, [0.16, -0.89, 2.5, 2.69, 3.6], 1, 0)
2026120818 north_cold cold 925 (56, [0.16, -0.89, 4.0, 3.87, 5.38], 1, 0) (56, [0.16, -0.89, 4.0, 3.87, 5.38], 1, 0)
2026120818 north_sea_occlusion occluded 10m (53, [0.29, -0.24, 3.47, 1.9, 8.55], 0, 0) (53, [0.29, -0.24, 3.47, 1.9, 8.55], 0, 0)
2026120818 north_sea_occlusion occluded 925 (53, [0.29, -0.24, 8.4, 2.33, 10.88], 0, 0) (53, [0.29, -0.24, 8.4, 2.33, 10.88], 0, 0)
2026120818 atlantic_cold cold 10m (38, [-0.01, -1.37, -0.17, 0.7, 2.3], 0, 0) (27, [0.03, -1.07, -0.12, 1.12, 2.27], 0, 0)
2026120818 atlantic_cold cold 925 (38, [-0.01, -1.37, -3.44, 1.73, 5.95], 0, 0) (27, [0.03, -1.07, -1.46, 2.83, 6.33], 0, 0)
2026120818 baltic_cold cold 10m (72, [0.05, -0.62, 1.25, -0.19, 4.18], 3, 20) (8, [-0.08, -0.13, 3.08, -7.12, 8.04], 0, 0)
2026120818 baltic_cold cold 925 (57, [0.01, -0.63, 0.92, 0.95, 6.88], 1, 0) (8, [-0.08, -0.13, 0.68, 6.27, 6.32], 0, 0)
2026120818 east_south_occlusion occluded 10m (47, [0.18, -0.34, 1.98, 1.3, 2.73], 0, 0) (11, [0.12, -0.2, 2.26, -5.8, 6.55], 0, 0)
2026120818 east_south_occlusion occluded 925 (47, [0.18, -0.34, 10.42, 3.63, 11.7], 0, 0) (11, [0.12, -0.2, 8.37, 8.99, 12.28], 0, 0)
2026120818 east_north_occlusion occluded 10m (81, [0.48, 0.17, 1.87, 1.78, 2.8], 15, 141) (0, [None, None, None, None, None], 0, 0)
2026120818 east_north_occlusion occluded 925 (81, [0.48, 0.17, 10.81, 1.18, 11.33], 30, 442) (0, [None, None, None, None, None], 0, 0)
2026120818 far_east_cold cold 10m (0, [None, None, None, None, None], 0, 0) (0, [None, None, None, None, None], 0, 0)
2026120818 far_east_cold cold 925 (0, [None, None, None, None, None], 0, 0) (0, [None, None, None, None, None], 0, 0)
2026120900 north_occlusion occluded 10m (3, [0.84, 0.48, 13.32, 9.8, 16.53], 2, 20) (3, [0.84, 0.48, 13.32, 9.8, 16.53], 2, 20)
2026120900 north_occlusion occluded 925 (3, [0.84, 0.48, 17.61, 11.33, 20.87], 2, 20) (3, [0.84, 0.48, 17.61, 11.33, 20.87], 2, 20)
2026120900 north_cold cold 10m (56, [0.21, -0.93, 2.94, 2.85, 4.36], 0, 0) (56, [0.21, -0.93, 2.94, 2.85, 4.36], 0, 0)
2026120900 north_cold cold 925 (56, [0.21, -0.93, 5.26, 4.13, 6.71], 0, 0) (56, [0.21, -0.93, 5.26, 4.13, 6.71], 0, 0)
2026120900 north_sea_occlusion occluded 10m (53, [0.27, -0.24, 4.1, 2.89, 9.0], 0, 0) (53, [0.27, -0.24, 4.1, 2.89, 9.0], 0, 0)
2026120900 north_sea_occlusion occluded 925 (53, [0.27, -0.24, 8.83, 2.27, 11.5], 0, 0) (53, [0.27, -0.24, 8.83, 2.27, 11.5], 0, 0)
2026120900 atlantic_cold cold 10m (38, [0.02, -1.38, -0.0, 0.73, 2.1], 0, 0) (27, [0.04, -1.12, 0.1, 1.08, 2.13], 0, 0)
2026120900 atlantic_cold cold 925 (38, [0.02, -1.38, -2.23, 2.4, 5.96], 0, 0) (27, [0.04, -1.12, -0.32, 4.2, 6.54], 0, 0)
2026120900 baltic_cold cold 10m (72, [0.08, -0.66, 1.14, -0.19, 4.19], 2, 20) (8, [-0.13, -0.17, 3.44, -6.79, 8.16], 0, 0)
2026120900 baltic_cold cold 925 (57, [0.02, -0.67, 2.85, 0.52, 8.21], 0, 0) (8, [-0.13, -0.17, 3.1, 7.41, 8.4], 0, 0)
2026120900 east_south_occlusion occluded 10m (47, [0.15, -0.59, 1.75, 1.05, 2.46], 0, 0) (11, [-0.02, -0.17, 2.45, -5.68, 6.2], 0, 0)
2026120900 east_south_occlusion occluded 925 (47, [0.15, -0.59, 9.81, 3.75, 11.25], 0, 0) (11, [-0.02, -0.17, 7.95, 9.0, 12.04], 0, 0)
2026120900 east_north_occlusion occluded 10m (81, [0.5, 0.06, 1.78, 1.87, 2.87], 15, 141) (0, [None, None, None, None, None], 0, 0)
2026120900 east_north_occlusion occluded 925 (81, [0.5, 0.06, 11.28, 1.52, 11.85], 25, 321) (0, [None, None, None, None, None], 0, 0)
2026120900 far_east_cold cold 10m (0, [None, None, None, None, None], 0, 0) (0, [None, None, None, None, None], 0, 0)
2026120900 far_east_cold cold 925 (0, [None, None, None, None, None], 0, 0) (0, [None, None, None, None, None], 0, 0)

```

## Script
```python
ref={"source":"https://opendata.dwd.de/weather/charts/analysis/Z__C_EDZW_20261209014639_tka01%2Cana_bwkman_dwdna_O_000000_000000_202612090000_WV12SW.png","sha256":"92fd31e4ba761db730ead4392202d1f6fff10eb94bdfbffb9b6ac76675f95688","projection":{"x0":890.3,"y0":-195.7774,"scale":2105.5284,"lon0":10,"width":1400},"picks":[["north_occlusion","occluded",[[857,119],[857,144],[855,166],[850,186],[841,205]]],["north_cold","cold",[[841,205],[827,223],[810,238],[790,251],[770,258],[745,266],[717,270],[693,269],[669,265]]],["north_sea_occlusion","occluded",[[816,282],[822,301],[827,325],[829,351],[829,373],[825,393],[820,418],[813,444],[814,464]]],["north_sea_warm","warm",[[814,464],[815,481],[813,500],[808,520],[800,538],[788,557],[772,573],[751,588],[728,599],[706,608],[680,614]]],["atlantic_warm","warm",[[462,237],[490,251],[519,273],[546,297],[573,329],[599,363],[625,393],[654,422],[677,443],[699,456]]],["atlantic_cold","cold",[[699,456],[720,467],[741,475],[759,477],[773,472],[789,465],[803,452],[815,435]]],["baltic_warm","warm",[[863,419],[868,440],[874,465],[883,489],[894,513],[906,535],[922,558],[939,575],[955,592]]],["baltic_cold","cold",[[955,592],[978,612],[1003,633],[1025,646],[1049,655],[1075,661],[1099,663],[1122,662],[1143,658],[1164,650],[1180,636],[1191,618]]],["east_south_occlusion","occluded",[[1191,618],[1199,599],[1205,579],[1209,558],[1208,535],[1204,514],[1197,491],[1187,470],[1176,452]]],["east_north_occlusion","occluded",[[1112,304],[1115,279],[1121,262],[1130,254],[1140,251],[1152,256],[1161,267],[1170,286],[1175,307],[1176,328],[1174,348],[1170,368],[1166,389],[1166,411],[1169,432],[1176,452]]],["far_east_cold","cold",[[1286,19],[1290,45],[1292,67],[1287,86],[1277,108],[1263,127],[1248,143],[1229,158],[1206,174],[1184,187],[1167,195]]]]}
import numpy as np,pickle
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

  interp=lambda a:RegularGridInterpolator((z.latitudes,z.longitudes),a,bounds_error=False,fill_value=np.nan)
  for name,kind,points in labs:
   scale=np.array([111.32*np.cos(np.deg2rad(np.mean(points[:,1]))),111.32])
   xy=points*scale
   arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
   u=np.linspace(0,arc[-1],max(3,round(arc[-1]/20)+1))
   xy=np.column_stack([np.interp(u,arc,xy[:,k]) for k in range(2)])
   t=np.gradient(xy,axis=0); t/=np.linalg.norm(t,axis=1)[:,None]
   ort=np.column_stack((-t[:,1],t[:,0]))
   def at(d): return ((xy+ort*d)/scale)[:,::-1]
   fp=interp(p)
   pl,pc,pr=[fp(at(d)) for d in (80,0,-80)]
   curv=.5*(pl+pr)-pc
   valley=np.minimum(pl,pr)-pc
   terr=interp(z.terrain)(at(0.))
   for lev in ('10m','925'):
    if lev=='10m': x,y=z._field('u10',h),z._field('v10',h)
    else:
     good=z._level_valid_mask(h,92500.)
     x,y=(np.where(good,z._field(f,h),np.nan) for f in ('u925','v925'))
    wind=[interp(a) for a in (x,y)]
    l,r=[np.column_stack([f(at(d)) for f in wind]) for d in (80,-80)]
    dw=l-r; curl=-np.sum(t*dw,axis=-1); conv=-np.sum(ort*dw,axis=-1); speed=np.linalg.norm(dw,axis=1)
    valid=np.isfinite(np.stack([curv,valley,curl,conv,speed])).all(axis=0)
    off=(terr<=10)&valid
    def desc(m):
     med=lambda v:round(float(np.median(v[m])),2) if m.any() else None
     joint=m&(valley>=.35)&(curl>=2.0)
     idx=np.flatnonzero(joint); bl=np.split(idx,np.where(np.diff(idx)!=1)[0]+1)
     runs=max((len(v) for v in bl),default=0)
     return int(m.sum()),[med(v) for v in (curv,valley,curl,conv,speed)],int(joint.sum()),round((u[1]-u[0])*max(0,runs-1))
    print(run,name,kind,lev,desc(valid),desc(off))
 z.close()

```
