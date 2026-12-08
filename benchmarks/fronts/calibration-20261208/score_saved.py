"""Reproduce the fixed scoring protocol without downloading the GRIBs."""
from tempfile import TemporaryDirectory
from pathlib import Path
import json

from front_benchmark import evaluate_case, load_fronts

ROOT = Path(__file__).resolve().parent
refs = json.loads((ROOT / "labels.json").read_text())
saved = json.loads((ROOT / "results.json").read_text())

with TemporaryDirectory() as tmp:
    path = Path(tmp) / "axis.geojson"

    def read(data):
        path.write_text(json.dumps(data))
        return load_fronts(path)

    for name, result in saved.items():
        for hour, entry in result.items():
            forecasts = read(entry["forecast"])
            labels = read(refs["labels-" + entry["labelHour"]])
            score = evaluate_case(forecasts, labels, radius_km=100, minimum_overlap=.60)
            keys = ("labelCount", "predictionCount", "truePositives", "falsePositives",
                    "falseNegatives", "correctTypes")
            outcomes = {k: score[k] for k in keys}
            assert outcomes == entry["expected"], (name, hour)
            print(name, hour, outcomes)
