import os,sys,pickle,json,functools
from pathlib import Path
from unittest.mock import patch
import numpy as np
import process_icon_eu_maps as m
import icon_eu_front_native as n
import front_engine as fe
import front_benchmark as b
import front_detection as fd
import front_analysis_v12 as av
from collections import Counter
run=sys.argv[1]
variant=sys.argv[2]
hours=int(sys.argv[3])
origin=av.IconSynopticFrontAnalyzer
grid,terrain,inputs,missing=pickle.loads(Path(run+'.pkl').read_bytes())
if missing: print('OPTIONAL REJECTIONS:',missing,flush=True)
labeled=json.loads(Path('labels.json').read_text())
def feature(line,props):
    arr=np.asarray(line)
    return dict(type='Feature',geometry=dict(type='LineString',coordinates=arr.tolist()),properties=props)
def safe(x):
    if isinstance(x,np.ndarray):return x.tolist()
    if isinstance(x,np.generic):return x.item()
    return str(x)
class Observe(origin):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.samples={}
    def _detect_hour(self,h):
        y=super()._detect_hour(h)
        if h in (0,6,12):
            self.samples[h]=[feature(z['coordinates'],{k:z.get(k) for k in ('gateStatus','candidateEvidence','deltaThetaW','deltaThetaW925','deltaTemperature','windShiftMs','pressureTroughHpa','thermalContrastFraction','frontWidthKm','ofaSpeedMps')}) for z in y]
        return y
    def close(self):
        try:
            self.data_collect={"kept": self.samples, "rejected":{h:self.rejected_candidates(h) for h in (0,6,12) if h <= hours}}
            Path(run+'-'+variant+'-diagnostics.json').write_text(json.dumps(self.data_collect,default=safe))
        finally:
            super().close()
def hook(original):
    @functools.wraps(original)
    def changed(*args,**kwargs):
        if variant.isdecimal():
            kwargs['sigma_km']=float(variant)
        out=original(*args,**kwargs)
        lower=kwargs.get('theta_w_lower')
        if variant=='vertical' and lower is not None and kwargs.get('return_fields'):
            kept,fields=out
            lon,lat=args[3:5]
            low=fd.detect_fronts_two_scale(
                lower,lon,lat,synoptic_sigma_km=90.,refine_sigma_km=40.,derivative_sigma_km=15.,
                corridor_km=120.,min_synoptic_support=.52,synoptic_min_length_km=300.,
                refine_min_length_km=180.,boundary_margin_km=av.BOUNDARY_MARGIN_KM)
            extra=fe.score_lines([c['coordinates'] for c in low],fields,
                min_length_km=kwargs.get('min_length_km',fe.MIN_LENGTH_KM),
                source='candidate-925-checked-at-850')
            for c in extra:
                x=c['coordinates']
                if any(max(fd.line_support_fraction(x,[y['coordinates']],85),
                           fd.line_support_fraction(y['coordinates'],[x],85))>=.55 for y in kept):
                    continue
                kept.append(c)
            return kept,fields
        return out
    return changed
with patch.object(n,'collect',return_value=(inputs,missing)),patch.object(n,'IconSynopticFrontAnalyzer',Observe),patch.object(fe,'detect_fronts',hook(fe.detect_fronts)),patch.object(fe,'SYNOPTIC_SIGMA_KM',float(variant) if variant.isdecimal() else fe.SYNOPTIC_SIGMA_KM):
    a,q=n.analyze(run,hours,grid,terrain,field_url=m.field_url,read_native=m.read_native,fetch=m.fetch)
Path(run+'-'+variant+'.json').write_text(json.dumps({'hours':a,'qc':q},default=safe))
def read(fc):
    p=Path(run+'-'+variant+'-scoring.json')
    p.write_text(json.dumps(fc))
    return b.load_fronts(p)
if run in ('2026120800','2026120812'):
    diagnostics=json.loads(Path(run+'-'+variant+'-diagnostics.json').read_text())
    for hr in ((6,12) if run=='2026120800' else (0,)):
        ref=labeled['labels-'+str(hr if run=='2026120800' else 12)]
        rl=read(ref)
        pl=read(a[hr])
        score=b.evaluate_case(pl,rl,100,.60)
        print(hr,variant,{k:score[k] for k in ('predictionCount','labelCount','truePositives','falsePositives','falseNegatives','correctTypes')},score['matches'],flush=True)
        for key in ('kept','rejected'):
            sample=diagnostics[key][str(hr)]
            if key=='kept': sample={'features':sample}
            f=read(sample)
            for i,x in enumerate(rl):
                if not f:continue
                val,j=max((b.line_match_score(x['coordinates'],y['coordinates']),j) for j,y in enumerate(f))
                if val<.20: continue
                print(hr,variant,key,ref['features'][i]['properties']['name'],round(val,3),sample['features'][j]['properties'],flush=True)
