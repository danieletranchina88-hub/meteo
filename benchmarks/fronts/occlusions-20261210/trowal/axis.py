"""Blind thickness-ridge tracing diagnostic. Geometry is NOT a surface front."""
import json
from pathlib import Path
import numpy as np
from front_locator import grid_metrics,smooth_km
from front_occlusion import find_low_centers
from front_engine import ridge_points,link_ridge_points,line_length_km
from front_benchmark import load_fronts,evaluate_case,line_match_score
from otr import geometry,sampler

def trace(fields,h):
    lon,lat=fields['lon'],fields['lat']; x,y=np.meshgrid(lon,lat)
    m=grid_metrics(lon,lat); valid=(fields['ps']>=93000)&np.isfinite(fields['fi500'])&np.isfinite(fields['fi925'])
    thick=np.where(valid,(fields['fi500']-fields['fi925'])/9.80665,np.nan)
    f,*_=geometry(np.where(valid,smooth_km(thick,50,m),np.nan),m)
    cutoff=-float(np.nanquantile(f,.05))
    F=np.where(valid,smooth_km(-f,25,m),np.nan)
    lows=find_low_centers(fields['pmsl']/100,lon,lat)
    lows=[a for a in lows if float(sampler(fields['pmsl']/100,lon,lat)([a['lat'],a['lon']])[0])<1010.]
    dist=np.full(x.shape,np.inf)
    for low in lows:
        dx=(x-low['lon'])*111.195*np.cos(np.deg2rad((y+low['lat'])/2))
        dist=np.minimum(dist,np.hypot(dx,(y-low['lat'])*111.195))
    r=ridge_points(F,lon,lat,metrics=m,floor=cutoff,mask=valid&(dist<=650))
    lines=[line for line in link_ridge_points(r) if line_length_km(line)>=200]
    return [{'coordinates':line,'frontType':'occluded','score':None} for line in lines],cutoff,len(lows)

def main():
    report={}
    for h in (0,6):
        with np.load(f'fields-2026121000-{h}.npz') as f:
            p,cutoff,n=trace(f,h)
        r=load_fronts(f'ref-{h:02d}.geojson')
        metrics=evaluate_case(p,r,100,.60)
        report[h]={'candidateCount':len(p),'lows':n,'cutoff':cutoff,'metrics':metrics,
          'bestByReference':[dict(type=t['frontType'],max=round(max((line_match_score(x['coordinates'],t['coordinates'],100.) for x in p),default=0.),4)) for t in r]}
    Path('axis-result.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report))
if __name__=='__main__': main()
