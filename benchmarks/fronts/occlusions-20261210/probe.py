ref={"source":"https://opendata.dwd.de/weather/charts/analysis/Z__C_EDZW_20261209014639_tka01%2Cana_bwkman_dwdna_O_000000_000000_202612090000_WV12SW.png","sha256":"92fd31e4ba761db730ead4392202d1f6fff10eb94bdfbffb9b6ac76675f95688","projection":{"x0":890.3,"y0":-195.7774,"scale":2105.5284,"lon0":10,"width":1400},"picks":[["north_occlusion","occluded",[[857,119],[857,144],[855,166],[850,186],[841,205]]],["north_cold","cold",[[841,205],[827,223],[810,238],[790,251],[770,258],[745,266],[717,270],[693,269],[669,265]]],["north_sea_occlusion","occluded",[[816,282],[822,301],[827,325],[829,351],[829,373],[825,393],[820,418],[813,444],[814,464]]],["north_sea_warm","warm",[[814,464],[815,481],[813,500],[808,520],[800,538],[788,557],[772,573],[751,588],[728,599],[706,608],[680,614]]],["atlantic_warm","warm",[[462,237],[490,251],[519,273],[546,297],[573,329],[599,363],[625,393],[654,422],[677,443],[699,456]]],["atlantic_cold","cold",[[699,456],[720,467],[741,475],[759,477],[773,472],[789,465],[803,452],[815,435]]],["baltic_warm","warm",[[863,419],[868,440],[874,465],[883,489],[894,513],[906,535],[922,558],[939,575],[955,592]]],["baltic_cold","cold",[[955,592],[978,612],[1003,633],[1025,646],[1049,655],[1075,661],[1099,663],[1122,662],[1143,658],[1164,650],[1180,636],[1191,618]]],["east_south_occlusion","occluded",[[1191,618],[1199,599],[1205,579],[1209,558],[1208,535],[1204,514],[1197,491],[1187,470],[1176,452]]],["east_north_occlusion","occluded",[[1112,304],[1115,279],[1121,262],[1130,254],[1140,251],[1152,256],[1161,267],[1170,286],[1175,307],[1176,328],[1174,348],[1170,368],[1166,389],[1166,411],[1169,432],[1176,452]]],["far_east_cold","cold",[[1286,19],[1290,45],[1292,67],[1287,86],[1277,108],[1263,127],[1248,143],[1229,158],[1206,174],[1184,187],[1167,195]]]]}
import math, numpy as np, pickle, json
from scipy.interpolate import RegularGridInterpolator
import front_analysis_v12 as av, front_occlusion as fo, front_benchmark as b
from front_locator import grid_metrics, smooth_km
def trace(low, fields, rads=np.arange(100.,651.,25.)):
 lon,lat=low['lon'],low['lat']; km=111.32*np.cos(np.deg2rad(lat))
 angles=np.arange(0.,360.,5.); rad=np.deg2rad(angles)[None,:]; rr=rads[:,None]
 cx=rr*np.cos(rad); cy=rr*np.sin(rad)
 def gather(i,off):
  z=rad+off/rr
  return fields[i](np.stack((lat+rr*np.sin(z)/111.32,lon+rr*np.cos(z)/km),axis=-1))
 def ridge(i,width):
  c=gather(i,0); a=gather(i,-width); z=gather(i,width)
  return np.minimum(c-a,c-z)
 upper=ridge(0,75.); lower=ridge(1,75.); trough=-np.maximum(gather(2,0)-gather(2,-75),gather(2,0)-gather(2,75))
 u=upper>=.8; v=upper-lower>=.35; t=trough>=.35; ok=u&v&t
 diag=(int(u.sum()),int((u&v).sum()),int((u&t).sum()),int(ok.sum()),int(np.isfinite(upper).sum()))
 paths=[]
 for sign in (-1,1):
  for i0 in range(len(rads)):
   for j0 in np.where(ok[i0])[0]:
    active={j0:(float(upper[i0,j0]),(j0,),0)}
    for i in range(i0+1,len(rads)):
     nxt={}
     for prev,(score,path,twist) in active.items():
      for delta in range(0,5):
       j=(prev+sign*delta)%len(angles)
       if not ok[i,j]: continue
       z=(score+float(upper[i,j]),path+(j,),twist+delta)
       if j not in nxt or z[0]>nxt[j][0]: nxt[j]=z
     active=nxt
     if not active: break
     for _,(score,path,twist) in active.items():
      if len(path)>=8 and twist*5>=50:
       ix=np.arange(i0,i+1); js=np.asarray(path)
       xy=np.c_[lon+cx[ix,js]/km,lat+cy[ix,js]/111.32]
       paths.append((score,xy))
 return max(paths,key=lambda x:x[0])[1] if paths else np.empty((0,2)),diag
def synthetic(kind):
 low={'lon':-8.,'lat':57.}
 def f(i):
  def model(q):
   y=(q[...,0]-57)*111.32;x=(q[...,1]+8)*111.32*np.cos(np.deg2rad(57))
   r=np.hypot(x,y);a=np.arctan2(y,x);phase=a-np.deg2rad((r-125)*.38)
   ridge=np.exp(-(2*np.sin(phase/2)*r/52.)**2)
   if kind=='curved_cold':
    z=(phase+np.pi)%(2*np.pi)-np.pi
    ridge=np.tanh(z/.16)
   elif kind=='no_front': ridge=np.zeros(r.shape)
   return (289+(3 if i==0 else .30)*ridge) if i<2 else 985+r/25-2*ridge
  return model
 return trace(low,[f(i) for i in range(3)])
for name in ['occluded','curved_cold','no_front']:
 q,n=synthetic(name); print('synthetic',name,len(q),n)
for run,hrs in [('2026120818',[6]),('2026120900',[0])]:
 with open(run+'.pkl','rb') as f: grid,_,ds,_=pickle.load(f)
 g=ds.get
 z=av.IconSynopticFrontAnalyzer(ds['t850'],ds['q850'],ds['u850'],ds['v850'],ds['h'],pressure_path=g('pmsl'),lower_temperature_path=g('t925'),lower_humidity_path=g('q925'),lower_u_wind_path=g('u925'),lower_v_wind_path=g('v925'),surface_pressure_path=g('ps'),downsample=1,use_threshold_climatology=False)
 mg=grid_metrics(z.longitudes,z.latitudes)
 labs=[]
 for name,k,picks in ref['picks']:
  if k!='occluded': continue
  pp=ref['projection']; pix=np.array(picks)-[pp['x0'],pp['y0']]
  xy=np.c_[pp['lon0']+np.rad2deg(np.arctan2(pix[:,0],pix[:,1])),90-2*np.rad2deg(np.arctan(np.hypot(*pix.T)/pp['scale']))];labs.append((name,xy))
 for h in hrs:
  p=z._pressure_hpa(h); fields=[]
  for lv in (850,925):
   raw=np.where(z._level_valid_mask(h,lv*100.),z._theta_w(h,lv),np.nan)
   sm=smooth_km(raw,30.,mg); sm[~np.isfinite(raw)]=np.nan
   fields.append(sm)
  fields.append(p)
  fs=[RegularGridInterpolator((z.latitudes,z.longitudes),x,bounds_error=False,fill_value=np.nan) for x in fields]
  for name,points in labs:
   meanlat=np.mean(points[:,1]); kx=111.32*np.cos(np.deg2rad(meanlat)); scale=np.array([kx,111.32])
   xy=points*scale; arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
   u=np.linspace(0,arc[-1],max(3,round(arc[-1]/20)))
   xy=np.column_stack([np.interp(u,arc,xy[:,k]) for k in range(2)])
   t=np.gradient(xy,axis=0)
   ort=np.column_stack((-t[:,1],t[:,0])); ort/=np.linalg.norm(ort,axis=1)[:,None]
   def at(d): return ((xy+ort*d)/scale)[:,::-1]
   a=np.arange(-120.,121.,20.)
   v=np.stack([np.column_stack([g(at(d)) for d in a]) for g in fs])
   terr=RegularGridInterpolator((z.latitudes,z.longitudes),z.terrain,bounds_error=False,fill_value=np.nan)(at(0.))
   sea=(terr<=10)&np.isfinite(v[:, :, :]).all(axis=(0,2))
   row=np.arange(v.shape[1])
   rid=np.minimum(v[0,:,6]-v[0,:,2],v[0,:,6]-v[0,:,10])
   lo=np.minimum(v[1,:,6]-v[1,:,2],v[1,:,6]-v[1,:,10])
   tr=np.minimum(v[2,:,2]-v[2,:,6],v[2,:,10]-v[2,:,6])
   qix=np.argmax(np.where(np.isfinite(v[0]),v[0],-np.inf),axis=1)
   dif=np.minimum(v[0,row,qix]-v[0,:,0],v[0,row,qix]-v[0,:,-1])
   candidate=(np.abs(a[qix])<120)&(dif>.8)
   metric=lambda x:round(float(np.median(x[sea])),2) if sea.any() else None
   print('oracle',run,name,len(sea),int(sea.sum()),[metric(x) for x in (rid,rid-lo,tr)],int((sea&candidate).sum()),metric(np.where(candidate,a[qix],0)),int((sea&(rid>=.8)).sum()),int((sea&(rid>=.8)&(rid-lo>=.35)).sum()),int((sea&(rid>=.8)&(rid-lo>=.35)&(tr>=.35)).sum()))
  lows=fo.find_low_centers(p,z.longitudes,z.latitudes)
  for low in lows:
   q,n=trace(low,fs)
   if n[3]: print('real',run,h,low,len(q),n,[(nm,round(b.line_match_score(q,v,100),4)) for nm,v in labs] if len(q)>1 else [])
 z.close()

