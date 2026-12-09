"""Re-read physical gates on saved candidate axes, without re-running tracking."""
import json, pickle, sys
from pathlib import Path
import numpy as np
from experiment import Audit, estimate, loc, BASELINE_OFFSET

path, report_path = map(Path, sys.argv[1:])
report=json.loads(report_path.read_text())
with path.open("rb") as stream:
    _, _, ds, _=pickle.load(stream)
engine=Audit(ds["t850"],ds["q850"],ds["u850"],ds["v850"],ds["h"],
             pressure_path=ds["pmsl"],lower_temperature_path=ds["t925"],lower_humidity_path=ds["q925"],
             surface_pressure_path=ds["ps"],surface_u_wind_path=ds["u10"],surface_v_wind_path=ds["v10"],
             downsample=1,use_threshold_climatology=False)
try:
    metrics=loc.grid_metrics(engine.longitudes,engine.latitudes)
    for h, stage in report["stages"].items():
        h=int(h)
        g=[]
        for level in (850,925):
            raw=engine._theta_w(h,level).copy()
            raw[~engine._level_valid_mask(h,level*100.)]=np.nan
            smoothed=loc.smooth_km(raw,35.,metrics)
            smoothed[~np.isfinite(raw)]=np.nan
            g.append(loc.gradient(smoothed,metrics))
        for d in stage["diagnostics"]:
            if "axis" not in d:
                continue
            axis=np.array(d["axis"]["geometry"]["coordinates"])
            edge=np.array(d["physicalProductionEdge"]["geometry"]["coordinates"])
            kx=111.32*np.maximum(np.cos(np.deg2rad(axis[:,1])),.25)
            normal=(edge-axis)*np.column_stack((kx,np.full(len(kx),111.32)))/BASELINE_OFFSET
            stats={}
            _, v=estimate(axis,normal,g,engine._sample,engine._surface_pressure_pa(h),engine._pressure_hpa(h),
                         engine._field("u10",h),engine._field("v10",h),engine.terrain,audit=stats)
            assert abs(float(np.mean(v))-d["fractionSupported"]) < .03
            d["gates"] = stats
            print(h, d["status"], stats)
finally:
    engine.close()
report_path.write_text(json.dumps(report,separators=(",",":")))
