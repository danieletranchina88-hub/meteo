"""Blind upper-ridge candidate corroboration: positive 925 vorticity and ascent.
Neither threshold is a published DWD rule. No label coordinates are read until scoring."""
import json
from pathlib import Path
import numpy as np
from axis import trace,load_fronts,evaluate_case
from otr import sample_line, sampler
from front_locator import grid_metrics,gradient,smooth_km

out={}
for h in (0,6):
    with np.load(f'fields-2026121000-{h}.npz') as c: a=dict(c)
    p,_,_=trace(a,h); lo,la=a['lon'],a['lat']; m=grid_metrics(lo,la)
    ok=a['ps']>=93000
    u,v=[np.where(ok,smooth_km(np.where(ok,a[k],np.nan),35,m),np.nan) for k in ('u925','v925')]
    z=(gradient(v,m)[0]-gradient(u,m)[1])/1000.
    w=smooth_km(np.where(a['ps']>=70500,a['omega700'],np.nan),35,m)
    components=[]
    for f in p:
        x=sample_line(f['coordinates'])
        vorticity=sampler(z,lo,la)(x)
        omega=sampler(w,lo,la)(x)
        joint=np.isfinite(vorticity)&np.isfinite(omega)&(vorticity>=1e-5)&(omega<=-.08)
        components.append(float(np.mean(joint)))
    r=load_fronts(f'ref-{h:02d}.geojson')
    out[h]={'corroborationFractions':components,
       'test':evaluate_case([f for f,s in zip(p,components) if s>=.60],r,100,.60)}
print(json.dumps(out))
Path('wind-result.json').write_text(json.dumps(out,indent=2))
