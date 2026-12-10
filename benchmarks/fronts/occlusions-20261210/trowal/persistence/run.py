"""One-factor ablation: keep a thickness candidate only if it persists hourly.
The reference charts are loaded only after all scored and retained lines are frozen.
One Dec 10 system already observed; this is calibration, never independent validation.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import numpy as np
from process_icon_eu_maps import read_native,field_url,fetch,regrid
from icon_eu_front_native import validate_native
from front_benchmark import load_fronts,evaluate_case,match_fronts
from axis import trace
RUN='2026121000'
p=Path(__file__).parent
pkg=p.parent if (p.parent/'axis.py').exists() else p.parent/'package'
variables={'ps':('PS',None,'Pa'),'pmsl':('PMSL',None,'Pa'),'fi500':('FI',500,'m2/s2'),'fi925':('FI',925,'m2/s2')}
def field(item):
    h,k=item; name,level,unit=variables[k]
    f=read_native(fetch(field_url(RUN,h,name,level)))
    validate_native(f,RUN,h,level,unit)
    return h,k,grid.apply(f).values[::-1]
def select(a,b):
    # Same geometric rule as verification, but with hourly candidate lines, no manual labels.
    return match_fronts(a,b,100.,.60)[1]
with ThreadPoolExecutor(12) as pool:
    lat,lon=pool.map(lambda k:read_native(fetch(field_url(RUN,0,k))),('CLAT','CLON'))
    grid=regrid(lat,lon)
    lon=grid.meta['lo1']+np.arange(grid.meta['nx'])*grid.meta['dx']
    lat=grid.meta['la2']+np.arange(grid.meta['ny'])*grid.meta['dy']
    hg={h:{'lon':lon,'lat':lat} for h in (0,1,2,5,6,7)
        if h not in (0,6) or not (pkg/f'fields-{RUN}-{h}.npz').exists()}
    for h,k,v in pool.map(field,[(h,k) for h in hg for k in variables]): hg[h][k]=v
candidates={}
for h in (0,1,2,5,6,7):
    if h in hg:
        candidates[h]=trace(hg[h],h)[0]
    else:
        with np.load(pkg/f'fields-{RUN}-{h}.npz') as f:
            assert np.allclose(lon,f['lon']) and np.allclose(lat,f['lat'])
            candidates[h]=trace(f,h)[0]
m12=select(candidates[1],candidates[2])
links01=match_fronts(candidates[0],candidates[1],100,.60)[0]
keep={0:{l['predictionIndex'] for l in links01 if l['labelIndex'] in m12},
      6:select(candidates[6],candidates[5])&select(candidates[6],candidates[7])}
(p/'frozen.json').write_text(json.dumps({h:{'all':[q['coordinates'].tolist() for q in candidates[h]],'kept':sorted(keep.get(h,[]))} for h in candidates}))
results={}
for h in (0,6):
    ref=load_fronts(pkg/f'ref-{h:02d}.geojson')
    a=candidates[h]
    results[h]={'raw':evaluate_case(a,ref,100,.60),'persistent':evaluate_case([q for i,q in enumerate(a) if i in keep[h]],ref,100,.60)}
print(json.dumps(results))
(p/'result.json').write_text(json.dumps(results,indent=2))
