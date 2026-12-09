"""Offline geometry-only ICON-EU experiment; never imported by the site."""
import argparse
import copy
import json
import pickle
from pathlib import Path
from unittest.mock import patch

import numpy as np
from scipy.ndimage import gaussian_filter1d
import front_analysis_v12 as av
import front_benchmark as benchmark
import front_character as ch
import front_locator as loc
import front_detection as detect
import icon_eu_front_native as native

TARGETS = {"2026120818": (0, 6), "2026120900": (0, 6, 12)}
BASELINE_OFFSET = ch.WARM_EDGE_FRACTION * av.fe.reference_front_scales(av.fe.SYNOPTIC_SIGMA_KM)["widthKm"]


def move(line, vector, distance):
    return av.IconSynopticFrontAnalyzer._offset_points(line, vector, distance)


def estimate(axis, normal, gradients, sample, ps, pmsl, u10, v10, terrain, *, audit=None):
    """Estimate intersection in log-pressure; 0 km is the 850 axis, not the current edge."""
    def profile(g, d):
        at = move(axis, normal, d)
        return tuple(sample(v, at) for v in g)
    if any(v is None for v in (ps, pmsl, u10, v10, terrain)):
        return np.full(len(axis), BASELINE_OFFSET), np.zeros(len(axis), dtype=bool)

    offsets = np.arange(-20., 60., 10.)
    signals = []
    for g in gradients:
        samples = [profile(g, d) for d in offsets]
        u = np.column_stack([x[0] for x in samples])
        v = np.column_stack([x[1] for x in samples])
        directional = u * normal[:, 0, None] + v * normal[:, 1, None]
        k = np.argmax(np.where(np.isfinite(directional), directional, -np.inf), axis=1)
        ix = np.arange(len(axis))
        along, mag = directional[ix, k], np.hypot(u[ix, k], v[ix, k])
        ok = (np.isfinite(directional).sum(axis=1) >= 6) & (k > 0) & (k < len(offsets)-1)
        ok &= (along >= .008) & (along >= .70 * mag)
        ok &= (along >= 1.08 * np.maximum(directional[:, 0], directional[:, -1]))
        signals.append((offsets[k], ok))
    a, ok850 = signals[0]
    b, ok925 = signals[1]
    slope = (b-a) / np.log(925. / 850.)
    at925 = move(axis, normal, b)
    surface = sample(ps, at925)
    # Anchor at our snapped 850 axis (0); the independently sampled 850 maximum
    # only corroborates localization and sets the relative shift.
    displacement = slope * np.log(surface / 85000.)
    projected = move(axis, normal, np.nan_to_num(displacement))
    warm, cold = (move(projected, normal, d) for d in (35., -35.))
    center_p, p_w, p_c = (sample(pmsl, where) for where in (projected, warm, cold))
    conv = sum((sample(w, cold) - sample(w, warm)) * normal[:, i] for i,w in enumerate((u10,v10)))
    terrain_values = np.stack([sample(terrain, x) for x in (axis, at925, projected, warm, cold)])
    surface_values = np.stack([sample(ps, x) for x in (axis, at925, projected, warm, cold)])
    gates = {
        "coherent_ridges": ok850 & ok925 & (np.abs(a) <= 10.) & (b-a >= 10.) & (b-a <= 40.),
        "above_ground": np.all(surface_values >= 92650., axis=0),
        "projection_range": (displacement >= 10.) & (displacement <= 75.),
        "pressure_span": np.ptp(surface_values, axis=0) <= 700.0,
        "terrain": (np.max(terrain_values, axis=0) < 400.) & (np.ptp(terrain_values, axis=0) <= 120.),
        "trough": (p_w + p_c) / 2. - center_p >= .12,
        "convergent_10m_wind": conv >= .6,
    }
    valid = np.logical_and.reduce(list(gates.values()))
    if audit is not None:
        audit.update({key:round(float(np.mean(mask)),4) for key,mask in gates.items()})
        audit["joint"] = round(float(np.mean(valid)),4)
    if np.mean(valid) < .60:
        return np.full(len(axis), BASELINE_OFFSET), valid
    # Unsupported vertices remain on production edge; smooth valid neighbours only.
    local = np.where(valid, displacement - BASELINE_OFFSET, 0)
    return BASELINE_OFFSET + np.where(valid, gaussian_filter1d(local, 1.4, mode="nearest"), 0), valid


def as_feature(line, props=None):
    return {"type":"Feature","properties":props or {},"geometry":{"type":"LineString","coordinates":np.asarray(line).tolist()}}


class Audit(av.IconSynopticFrontAnalyzer):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.axes = {}
        self.audit = {}
        self.reference_hours = set()

    def _detect_hour(self, h):
        original = ch.snap_to_zone_axis
        captures = []
        def snap(line, normal, magnitude, sampler, **kwargs):
            axis, shift = original(line, normal, magnitude, sampler, **kwargs)
            captures.append((axis.copy(), np.asarray(normal).copy()))
            return axis, shift
        if h not in self.reference_hours:
            return super()._detect_hour(h)
        with patch.object(ch, "snap_to_zone_axis", snap):
            items = super()._detect_hour(h)
        self.axes[h] = captures
        self.audit[h] = {
            "accepted": [as_feature(x["coordinates"], {"gateStatus":x.get("gateStatus")}) for x in items],
        }
        return items


def project_feature(feature, captures, estimate_axis, grid, neighbors):
    line = np.asarray(feature["geometry"]["coordinates"])
    if feature["properties"].get("frontType") != "warm":
        return feature, {"status":"not-warm"}
    segments = feature["properties"].get("segmentTypes") or []
    if any(x.get("type", x.get("frontType", "warm")) != "warm" for x in segments):
        return feature, {"status":"mixed-line"}
    if not captures:
        return feature, {"status":"no-physical-axis"}
    scored = [(benchmark.line_match_score(line, ch.place_on_warm_edge(axis, normal, BASELINE_OFFSET), 45.), i)
              for i,(axis,normal) in enumerate(captures)]
    overlap, index = max(scored)
    if overlap < .65:
        return feature, {"status":"no-unambiguous-axis","overlap":overlap}
    if sum(s >= overlap - .05 and s >= .65 for s,_ in scored) > 1:
        return feature, {"status":"ambiguous-axis","overlap":overlap}
    axis, normal = captures[index]
    edge = ch.place_on_warm_edge(axis, normal, BASELINE_OFFSET)
    distance, valid = estimate_axis(axis, normal)
    planned = move(axis, normal, distance)
    details = {"axis":as_feature(axis), "physicalProductionEdge":as_feature(edge),
               "pressureProjection":as_feature(planned), "overlap":overlap,
               "fractionSupported":float(np.mean(valid))}
    if np.mean(valid) < .60:
        return feature, dict(details,status="insufficient-vertical-or-surface-evidence")
    # Transfer only the replacement delta to the already tracked line.  Vertex
    # matching is against the production edge, not the DWD labels.
    kscale = 111.32 * np.array([np.cos(np.deg2rad(np.mean(line[:,1]))),1.])
    paired = np.linalg.norm((line[:,None,:] - edge[None,:,:]) * kscale, axis=2)
    idx = np.argmin(paired,axis=1)
    use = (paired[np.arange(len(line)),idx] <= 40.) & valid[idx]
    for neighbor in neighbors:
        other = native.dense_points(neighbor, grid.meta)
        if len(other):
            use &= np.min(np.linalg.norm((line[:,None,:] - other[None,:,:]) * kscale, axis=2),axis=1) > 40.
    delta = (planned-edge)[idx]
    changed = line + np.where(use[:,None],delta,0.)
    trial = copy.deepcopy(feature)
    trial["geometry"]["coordinates"] = changed.tolist()
    if not native.supported_feature(trial, grid) or native._piece_length_km(changed) > 1.25 * native._piece_length_km(line):
        return feature, dict(details,status="coverage-or-geometry")
    shifts = np.linalg.norm((changed-line)*kscale,axis=1)
    return trial, dict(details,status="shifted" if np.any(shifts > .1) else "no-shift",
                       changedVertices=int(np.sum(shifts > .1)), maxChangeKm=float(np.max(shifts)))


def run_experiment(path, references):
    run = path.stem
    with path.open("rb") as stream:
        grid, _, ds, missing = pickle.load(stream)
    hmax = len(ds["t850"].step) - 1
    get=ds.get
    engine = Audit(ds["t850"],ds["q850"],ds["u850"],ds["v850"],ds["h"],
                   pressure_path=get("pmsl"), lower_temperature_path=get("t925"), lower_humidity_path=get("q925"),
                   lower_u_wind_path=get("u925"),lower_v_wind_path=get("v925"),
                   upper_temperature_path=get("t700"),upper_humidity_path=get("q700"),
                   upper_u_wind_path=get("u700"),upper_v_wind_path=get("v700"),
                   mid_u_wind_path=get("u500"),mid_v_wind_path=get("v500"),geopotential_500_path=get("fi500"),
                   surface_pressure_path=get("ps"),surface_u_wind_path=get("u10"),surface_v_wind_path=get("v10"),
                   omega_700_path=get("omega700"),downsample=1,method=native.FRONT_METHOD,source="ICON-EU",
                   tendency_window_hours=3,ml_guidance=None,use_threshold_climatology=False)
    grid_metrics=loc.grid_metrics(engine.longitudes,engine.latitudes)
    if engine.available_hours != list(range(hmax+1)):
        raise ValueError("non-contiguous hourly inputs")
    engine.reference_hours = set(TARGETS[run])
    out = {}
    try:
        for h in sorted(engine.reference_hours):
            fc=engine.analyze(h)
            engine.audit[h]["rejected"] = engine.rejected_candidates(h)["features"]
            baseline=[v for f in fc["features"] for v in native.clip_to_coverage(f,grid)]
            g=[]
            for level in (850,925):
                raw=engine._theta_w(h,level).copy()
                raw[~engine._level_valid_mask(h,level*100.)]=np.nan
                smoothed=loc.smooth_km(raw, 35., grid_metrics)
                smoothed[~np.isfinite(raw)] = np.nan
                g.append(loc.gradient(smoothed,grid_metrics))
            def project(axis, normal):
                return estimate(axis,normal,g,engine._sample,engine._surface_pressure_pa(h),
                                engine._pressure_hpa(h),engine._field("u10",h),engine._field("v10",h),engine.terrain)
            new=[]; diag=[]
            for i,f in enumerate(baseline):
                v,d=project_feature(f,engine.axes.get(h,[]),project,grid,baseline[:i]+baseline[i+1:])
                new.append(v); diag.append(d)
            collection = lambda f: {"type":"FeatureCollection","features":f}
            out[h]={"baseline":collection(baseline),"trial":collection(new),"diagnostics":diag,
                    "funnel":engine._pipeline_diag[h],"upstream":engine.audit[h]}
        return {"run":run,"hours":hmax+1,"missing":missing,"stages":out,"qa":engine.analysis_summary}
    finally:
        engine.close()


def evaluate(results, references, scratch):
    tmp=scratch / (results["run"] + "-scoring.geojson")
    def fronts(f):
        tmp.write_text(json.dumps(f))
        return benchmark.load_fronts(tmp)
    for h,entry in results["stages"].items():
        ref=fronts(references[h]); p=fronts(entry["baseline"]); q=fronts(entry["trial"])
        entry["scores"]={"baseline":benchmark.evaluate_case(p,ref,100,.60),"trial":benchmark.evaluate_case(q,ref,100,.60)}
        names=[z["properties"]["name"] for z in references[h]["features"]]
        for k,r in (("baseline",p),("trial",q),("accepted",fronts({"features":entry["upstream"]["accepted"]})),
                    ("rejected",fronts({"features":entry["upstream"]["rejected"]}))):
            entry.setdefault("best",{})[k]={name:(round(max((benchmark.line_match_score(x["coordinates"],l["coordinates"],100.)
                                                                            for x in r),default=0),4))
                                                      for name,l in zip(names,ref)}
        print(results["run"],h,"status",[(d["status"],d.get("fractionSupported")) for d in entry["diagnostics"]],
              "matches",[(k,v["truePositives"],v["falsePositives"]) for k,v in entry["scores"].items()],flush=True)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("cache", type=Path)
    cli.add_argument("references",type=Path)
    cli.add_argument("output",type=Path)
    args=cli.parse_args()
    refs={int(k):v for k,v in json.loads(args.references.read_text())[args.cache.stem].items()}
    report=run_experiment(args.cache,refs)
    evaluate(report,refs,args.output.parent)
    args.output.write_text(json.dumps(report,default=lambda x:x.tolist() if isinstance(x,np.ndarray) else x.item()))
