"""Re-score the archived geometry on the frozen benchmark criterion."""
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from front_benchmark import evaluate_case,load_fronts

here=Path(__file__).parent
refs=json.loads((here/"labels.json").read_text())
with TemporaryDirectory() as d:
    p=Path(d)/"line.geojson"
    def fronts(f):
        p.write_text(json.dumps(f))
        return load_fronts(p)
    for saved in sorted(here.glob("*.json.gz")):
        report=json.loads(gzip.decompress(saved.read_bytes()))
        for h,entry in report["stages"].items():
            labels=fronts(refs[report["run"]][h])
            for mode in ("baseline","trial"):
                result=evaluate_case(fronts(entry[mode]),labels,100,.60)
                assert result==entry["scores"][mode], (saved,h,mode)
                print(report["run"],h,mode,"TP/FP/FN",result["truePositives"],result["falsePositives"],result["falseNegatives"])
