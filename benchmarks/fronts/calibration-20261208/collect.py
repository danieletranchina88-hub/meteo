import os,sys,pickle
from pathlib import Path
import process_icon_eu_maps as m
import icon_eu_front_native as n
run=sys.argv[1]
hours=int(sys.argv[2])
def fetch(url, optional=False):
    v=m.fetch(url,optional=optional)
    return v
lat,lon,h=[m.read_native(fetch(m.field_url(run,0,k))) for k in ('CLAT','CLON','HSURF')]
grid=m.regrid(lat,lon)
inputs,missing=n.collect(run,hours,grid,h,field_url=m.field_url,read_native=m.read_native,fetch=fetch,workers=12)
Path(run+'.pkl').write_bytes(pickle.dumps((grid,h,inputs,missing), protocol=5))
