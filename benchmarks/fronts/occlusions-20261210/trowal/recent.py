"""Fetch selected DWD fields only for independently checked valid times."""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from process_icon_eu_maps import read_native,field_url,fetch,regrid
from icon_eu_fronts import specific_humidity
from icon_eu_front_native import validate_native
from front_locator import grid_metrics,smooth_km
from thermodynamics import equivalent_potential_temperature_k
from front_occlusion import find_low_centers
from otr import sector, geometry, evaluate

RUN='2026121000'
fields={'u925':('U',925),'v925':('V',925),'omega700':('OMEGA',700),'ps':('PS',None),'pmsl':('PMSL',None),
        **{f'fi{p}':('FI',p) for p in (500,925,1000)},
        **{f'{k}{p}':(k.upper(),p) for p in (700,850) for k in ('t','relhum')}}
with ThreadPoolExecutor(max_workers=10) as pool:
    lat,lon=pool.map(lambda k:read_native(fetch(field_url(RUN,0,k))),('CLAT','CLON'))
    grid=regrid(lat,lon)
    lon=grid.meta['lo1']+np.arange(grid.meta['nx'])*grid.meta['dx']
    lat=grid.meta['la2']+np.arange(grid.meta['ny'])*grid.meta['dy']
    m=grid_metrics(lon,lat)
    out={}
    for h in (0,6):
        def read(pair):
            k,(name,lev)=pair
            f=read_native(fetch(field_url(RUN,h,name,lev)))
            unit = {'PS':'Pa','PMSL':'Pa','FI':'m2/s2','T':'K','RELHUM':'%','U':'m/s','V':'m/s','OMEGA':'Pa/s'}
            validate_native(f,RUN,h,lev,unit[name])
            return k,grid.apply(f).values[::-1]
        a=dict(pool.map(read,fields.items()))
        np.savez_compressed(f"fields-{RUN}-{h}.npz",lon=lon,lat=lat,**a)
        def thermal(p):
            valid=(a['ps']>=(p+5)*100)&np.isfinite(a[f't{p}'])&np.isfinite(a[f'relhum{p}'])
            t=np.where(valid,a[f't{p}'],np.nan)
            q=specific_humidity(a[f'relhum{p}'],t,p*100)
            return np.where(valid,smooth_km(equivalent_potential_temperature_k(p*100,t,q),50.,m),np.nan)
        lows=find_low_centers(a['pmsl']/100.,lon,lat)
        ref=json.loads(Path(f'ref-{h:02d}.geojson').read_text())
        d=sector(thermal(700),thermal(850),lon,lat,lows)
        out[h]={'thetae':evaluate(d,lon,lat,ref),'thickness':{}}
        for p in (925,1000):
            valid=(a['ps']>=(p+5)*100)&np.isfinite(a['fi500'])&np.isfinite(a[f'fi{p}'])
            thick=np.where(valid,(a['fi500']-a[f'fi{p}'])/9.80665,np.nan)
            # Punctual F, no cyclone cluster or cutoff imported from Naud. Output diagnostic only.
            f,*_=geometry(np.where(valid,smooth_km(thick,50.,m),np.nan),m)
            # Naud used a scaled field. Use quantile for the exploratory map only, not a threshold calibration.
            t=float(np.nanquantile(f,.05))
            fx=np.isfinite(f)&(f<t)
            out[h]['thickness'][p]=dict(coverage=float(np.mean(np.isfinite(f))),threshold=t,
                result=evaluate(dict(valid=np.isfinite(f),sector=fx,paired=fx),lon,lat,ref))
        print(h,json.dumps(out[h]),flush=True)
Path('recent.json').write_text(json.dumps(out,indent=2))
