"""Freeze historical *candidate* cases from the independent DWD extraction only.
No forecasts/reanalysis are read. Spot-check source charts before scoring.
"""
import hashlib,json,math,re,sys,tarfile
from collections import Counter
from datetime import datetime
from pathlib import Path
src=Path(sys.argv[1])
assert hashlib.md5(src.read_bytes()).hexdigest()=='e9a9c26a5d5d10b6f83d7d5726115a50'
domains={'atlantic':(-19,-5,42,64),'continental':(5,27,42,60),'alps_coast':(1,18,40,49)}
cells=[('development','atlantic','2016','positive'),('development','continental','2017','positive'),
       ('development','alps_coast','2018','control'),('reserved','atlantic','2019','positive'),
       ('reserved','continental','2020','positive'),('reserved','alps_coast','2015','control')]
near={k:(x0-3,x1+3,y0-2,y1+2) for k,(x0,x1,y0,y1) in domains.items()}
source_re=re.compile(r'/fr(\d{8})_(\d{2})\.txt$')
pair=re.compile(r'\[\s*([-+.\deE]+)\s*,\s*([-+.\deE]+)\s*\]')
def dist(a,b):
    phi,psi=map(math.radians,(a[1],b[1]))
    dl=math.radians(b[0]-a[0])
    h=math.sin((phi-psi)/2)**2+math.cos(phi)*math.cos(psi)*math.sin(dl/2)**2
    return 12742*math.asin(math.sqrt(min(1,h)))
def clip(line,box):
    x0,x1,y0,y1=box
    paths=[]
    for a,b in zip(line,line[1:]):
        if abs(b[0]-a[0])>180 or dist(a,b)>180: continue
        lo,hi=0.,1.
        for start,end,mn,mx in ((a[0],b[0],x0,x1),(a[1],b[1],y0,y1)):
            if start==end:
                if not mn<=start<=mx: hi=-1
                continue
            l,r=sorted(((mn-start)/(end-start),(mx-start)/(end-start)))
            lo=max(lo,l); hi=min(hi,r)
        if hi<=lo: continue
        q=lambda t: tuple(round(x+(y-x)*t,6) for x,y in zip(a,b))
        p0,p1=q(lo),q(hi)
        if paths and paths[-1][-1]==p0: paths[-1].append(p1)
        else: paths.append([p0,p1])
    return paths
def lengths(line):
    return sum(dist(a,b) for a,b in zip(line,line[1:]))
best={}; observed=Counter()
with tarfile.open(src,'r|gz') as f:
    for m in f:
        match=source_re.search(m.name)
        if not m.isfile() or not match or not 1<=m.size<=150000: continue
        d,h=match.groups(); stamp=datetime.strptime(d+h,'%Y%m%d%H')
        if h not in ('00','12') or stamp.month not in (1,2,3,10,11,12): continue
        data=f.extractfile(m).read()
        fronts=[]
        for i,line in enumerate(data.decode('ascii').splitlines()):
            kind=line.split(' ',1)[0].strip()
            if kind not in ('occ','warm','cold'): continue
            coords=[((float(lon)+180)%360-180,float(lat)) for lat,lon in pair.findall(line)]
            if len(coords)>=2: fronts.append((i,kind,coords))
        for split,reg,year,kind in cells:
            if d[:4]!=year: continue
            box=domains[reg]
            label=[]
            for i,k,line in fronts:
                for segment in clip(line,box):
                    km=lengths(segment)
                    if km>=100: label.append((i,k,km,segment))
            if kind=='positive':
                strength=max((v[2] for v in label if v[1]=='occ'),default=0)
                if strength<450: continue
            else:
                if any(k=='occ' and clip(line,near[reg]) for _,k,line in fronts): continue
                strength=max((v[2] for v in label if v[1]=='cold'),default=0)
                if strength<300: continue
            cell=f'{split}/{reg}/{kind}'
            observed[cell]+=1
            if (strength,m.name)<best.get(cell,(-1,'',None))[:2]: continue
            case={'validUTC':stamp.isoformat()+'Z','sourceMember':m.name,'sourceSHA256':hashlib.sha256(data).hexdigest(),
                  'clipBounds':box,'eligibility':'candidate_only_review_original_DWD_first',
                  'reference':{'type':'FeatureCollection','features':[
                  {'type':'Feature','properties':{'frontType':'occluded' if k=='occ' else k,'archiveLine':i,'lengthKm':round(km,2)},
                   'geometry':{'type':'LineString','coordinates':s}} for i,k,km,s in label]}}
            best[cell]=(strength,m.name,case)
out={'source':'https://doi.org/10.5281/zenodo.5785817','license':'CC BY 4.0','author':'Stefan Niebler; DWD charts',
     'warning':'No verified ground truth yet. Do not tune on reserved cases or infer subtype, stationary class or motion.',
     'eligibleSamples':dict(observed),'cases':{key:best[key][2] for key in sorted(best)}}
assert len(best)==len(cells)
Path(sys.argv[2]).write_text(json.dumps(out,separators=(',',':'))+'\n')
for key,v in out['cases'].items(): print(key,v['validUTC'],[(x['properties']['frontType'],x['properties']['lengthKm']) for x in v['reference']['features']])
