"""Diagnostic only: score predicted warm and cold subsegments separately."""
import json,sys
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from front_benchmark import evaluate_case,load_fronts,line_match_score
from icon_eu_fronts import _arc_fractions,_piece_length_km
from experiment import as_feature

def subdivision(features):
    for f in features:
        p=f["properties"]
        types=p.get("segmentTypes") or []
        if len(types)<2:
            yield f
            continue
        coords=np.asarray(f["geometry"]["coordinates"])
        arc=np.asarray(_arc_fractions(coords))
        for seg in types:
            a,b=(float(seg[k]) for k in ("start","end"))
            inside=(arc>a)&(arc<b)
            xs=np.r_[a,arc[inside],b]
            points=np.column_stack([np.interp(xs,arc,coords[:,k]) for k in range(2)])
            length=_piece_length_km(points)
            if length>=100.:
                yield as_feature(points,{**p,"frontType":seg["type"]})

def diagnostic(report, references):
    refs=references[report["run"]]
    with TemporaryDirectory() as d:
        path=Path(d)/"axes.geojson"
        def fronts(fc):
            path.write_text(json.dumps(fc))
            return load_fronts(path)
        result={}
        for h,entry in report["stages"].items():
            ref=fronts(refs[h])
            p=fronts({"features":list(subdivision(entry["baseline"]["features"]))})
            result[h]=evaluate_case(p,ref,100,.60)
            result[h]["best"]={f["properties"]["name"]:max(
                (round(line_match_score(x["coordinates"],r["coordinates"],100.),4),
                 x["frontType"]) for x in p)
                for f,r in zip(refs[h]["features"],ref)}
        return result

if __name__=="__main__":
    refs=json.loads(Path(sys.argv[1]).read_text())
    for name in sys.argv[2:]:
        p=Path(name)
        report=json.loads(p.read_text())
        result=diagnostic(report,refs)
        print(name,json.dumps(result))
        report["segmentDiagnostic"]=result
        p.write_text(json.dumps(report,separators=(",",":")))
