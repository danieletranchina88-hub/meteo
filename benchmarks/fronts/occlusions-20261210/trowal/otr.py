"""Offline occlusion-sector diagnostic, not a surface front classifier.

Naud et al. (2023), doi:10.1002/qj.4491, Eq. 3 on their thickness:
|grad(phi)| div(grad(phi)/|grad(phi)|) = t^T H(phi) t.
Here phi is 700-hPa equivalent potential temperature, a proxy, not thickness.
Keep low wind/vertical ascent as diagnostics, not substitutes for the thermal ridge.
"""
import json
import pickle
from pathlib import Path
import numpy as np
from scipy.interpolate import RegularGridInterpolator
from front_locator import gradient, grid_metrics, smooth_km
from thermodynamics import equivalent_potential_temperature_k
from front_occlusion import find_low_centers

def geometry(phi, metrics):
    gx, gy = gradient(phi, metrics)
    xx, xy = gradient(gx, metrics)
    yx, yy = gradient(gy, metrics)
    xy = (xy+yx)/2
    g = np.hypot(gx,gy)
    # Naud F has no direction at a critical point; do not silently make one up.
    with np.errstate(divide='ignore',invalid='ignore'):
        f = (gy**2*xx-2*gx*gy*xy+gx**2*yy)/g**2
    f = np.where(g>=1e-5, f, np.nan)
    principal = (xx+yy-np.hypot(xx-yy, 2*xy))/2
    a = .5*np.arctan2(-2*xy,yy-xx)
    return f, principal, np.cos(a), np.sin(a), gx, gy

def sampler(a, lon, lat):
    return RegularGridInterpolator((lat,lon),a,bounds_error=False,fill_value=np.nan)

def offset(lon,lat,nx,ny,d):
    return np.stack((lat+ny*d/111.195,lon+nx*d/(111.195*np.cos(np.deg2rad(lat)))),axis=-1)

def sector(phi700,phi850,lon,lat,lowcentres):
    m=grid_metrics(lon,lat); xx,yy=np.meshgrid(lon,lat)
    f,p,nx,ny,gx,gy=geometry(phi700,m)
    ups=[sampler(w,lon,lat) for w in (phi700,gx,gy)]
    mid=sampler(phi850,lon,lat)
    minus,plus=[offset(xx,yy,nx,ny,d) for d in (-90,90)]
    wall_left=nx*ups[1](minus)+ny*ups[2](minus)
    wall_right=nx*ups[1](plus)+ny*ups[2](plus)
    upper_pair=np.minimum(wall_left,-wall_right)
    d=np.full(xx.shape,np.inf)
    for low in lowcentres:
        dx=(xx-low['lon'])*111.195*np.cos(np.deg2rad((yy+low['lat'])/2))
        d=np.minimum(d,np.hypot(dx,(yy-low['lat'])*111.195))
    # Exploratory scales: 0.01 K/km opposing derivatives at both walls,
    # 1 K per 100 km as an order-of-magnitude, not a climatological threshold.
    # Require relative warmth somewhere on the weaker/tilted lower profile.
    q=[]
    for shift in (-90,-45,0,45,90):
        c=mid(offset(xx,yy,nx,ny,shift))
        l=mid(offset(xx,yy,nx,ny,shift-90))
        r=mid(offset(xx,yy,nx,ny,shift+90))
        q.append(np.minimum(c-l,c-r))
    q=np.stack(q)
    j=np.argmax(np.where(np.isfinite(q),q,-np.inf),axis=0)
    lower_peak=np.take_along_axis(q,j[None],axis=0)[0]
    valid=np.isfinite(f) & np.isfinite(upper_pair) & np.isfinite(lower_peak)
    measured=(valid&(d<=650)&(f<=-1e-4)&(p<0)&(upper_pair>=.01))
    paired=measured&(lower_peak>=.50)
    return dict(valid=valid,sector=measured,paired=paired,ridge=-f,
                wall=upper_pair,lower=lower_peak)

def native(ds,key,h):
    a=ds[key]['field']
    return a.isel(step=h,missing_dims='ignore').squeeze(drop=True).values

def make_fields(ds,h):
    lon=np.asarray(ds['t850'].longitude); lat=np.asarray(ds['t850'].latitude)
    desc=lat[0]>lat[-1]
    if desc: lat=lat[::-1]
    def field(key):
        a=native(ds,key,h)
        return a[::-1] if desc else a
    ps=field('ps'); pmsl=field('pmsl')/100.
    assert 8e4<np.nanmedian(ps)<1.1e5 and 850<np.nanmedian(pmsl)<1100
    m=grid_metrics(lon,lat)
    def height(p):
        t,q=field('t'+str(p)),field('q'+str(p))
        ok=(ps>=(p+5)*100)&np.isfinite(t)&np.isfinite(q)
        a=equivalent_potential_temperature_k(p*100,np.where(ok,t,np.nan),np.where(ok,q,np.nan))
        return np.where(ok,smooth_km(a,50.,m),np.nan)
    return lon,lat,height(700),height(850),find_low_centers(pmsl,lon,lat)

def unit():
    lon=np.linspace(-10,10,101); lat=np.linspace(40,50,101); x,y=np.meshgrid(lon,lat)
    warm=8*np.exp(-((x+.10*(y-45))/.95)**2)+.18*(y-45)
    c=np.abs(x+.10*(y-45))<=.16
    low=[dict(lon=0,lat=45)]
    a=sector(warm,warm,lon,lat,low)
    assert a['paired'][c].sum()>20
    for z in [3*x+.2*y,3*np.tanh((x+.1*(y-45))/.5)+.2*y, -warm,np.full(x.shape,np.nan)]:
        assert not sector(z,z,lon,lat,low)['paired'][c].any()
    assert not sector(warm,warm,lon,lat,[])['paired'].any()
    assert not sector(warm,np.full(x.shape,np.nan),lon,lat,low)['paired'].any()

def sample_line(coordinates):
    a=np.asarray(coordinates); lat0=a[:,1].mean()
    sc=np.array([111.195*np.cos(np.deg2rad(lat0)),111.195])
    z=a*sc
    t=np.r_[0,np.cumsum(np.linalg.norm(np.diff(z,axis=0),axis=1))]
    u=np.linspace(0,t[-1],1+max(2,round(t[-1]/20)))
    return np.column_stack([np.interp(u,t,z[:,i])/sc[i] for i in [1,0]])

def evaluate(fields,lon,lat,reference):
    all=[]
    for i,feature in enumerate(reference['features']):
        p=feature['properties']; x=sample_line(feature['geometry']['coordinates'])
        def around(a):
            r=sampler(a,lon,lat)
            # Convenient bound only, not a line match: ±100 km in 8 directions.
            d=[(0,0)]+[(rad*np.cos(t),rad*np.sin(t)) for rad in (25,50,75,100)
                       for t in np.arange(8)*np.pi/4]
            return np.stack([r(offset(x[:,1],x[:,0],u,v,1),method='nearest') for u,v in d])
        vs=around(fields['valid'].astype(float))
        eligible=vs[0]==1
        sec=around(fields['sector'].astype(float)); pair=around(fields['paired'].astype(float))
        all.append(dict(name=p['name'],kind=p['frontType'],index=i,n=len(x),valid=int(eligible.sum()),
                        sectorOn=int((sec[0]==1).sum()),pairedOn=int((pair[0]==1).sum()),
                        pairedWithin100=int(np.any(pair==1,axis=0).sum())))
    return all

if __name__=='__main__':
    unit()
    reference=json.loads(Path('ref-09-00.geojson').read_text())
    out={}
    for run,h in [('2026120818',6),('2026120900',0)]:
        # Only use the replay pickles you generated with the repository collector.
        with open(Path(__import__('os').environ.get('REPLAY_DIR','.')) / (run+'.pkl'),'rb') as f: _,_,ds,_=pickle.load(f)
        lon,lat,a,b,lows=make_fields(ds,h)
        d=sector(a,b,lon,lat,lows)
        out[run]={'occSectorCells':int(d['sector'].sum()),'pairedCells':int(d['paired'].sum()),
                  'lows':len(lows),'reference':evaluate(d,lon,lat,reference)}
    Path('result.json').write_text(json.dumps(out,indent=2))
    print(json.dumps(out))
