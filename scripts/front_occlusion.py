"""Occlusion detection for tracked fronts (documento sez. 14).

An occlusion is not decided from a single-hour theta-w gradient. It is the
topological situation in which a **cold front catches up to the warm front
around a common surface low**: the two boundaries meet at a triple point and
the segment that wraps from the triple point toward the low centre is the
occluded front.

This module works on the *already published* fronts of one hour plus the
mean-sea-level pressure field, so it uses spatial context (a real pressure
minimum, two fronts anchored to it, a narrow warm sector) rather than a local
gradient trick. It is deliberately conservative: when the configuration is not
clearly an occluding wave, nothing is relabelled.
"""

from __future__ import annotations

import numpy as np
from scipy.interpolate import RegularGridInterpolator

EARTH_KM_PER_DEG = 111.32


def _project_km(coordinates: np.ndarray, mean_lat_rad: float) -> np.ndarray:
    scale_lon = EARTH_KM_PER_DEG * np.cos(mean_lat_rad)
    return np.column_stack((coordinates[:, 0] * scale_lon,
                            coordinates[:, 1] * EARTH_KM_PER_DEG))


def _arc_km(xy):
    return np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]


def _vector_at(xy, arc, at, sign, distance=100.0):
    """Direction along a branch at fixed physical distance, not vertex count."""
    target = arc[at] + sign * distance
    if not 0.0 <= target <= arc[-1]:
        return None
    point = np.array([np.interp(target, arc, xy[:, i]) for i in range(2)])
    vector = point - xy[at]
    length = np.linalg.norm(vector)
    return vector / length if length >= 0.5 * distance else None


def _junction_candidates(cold_line, warm_line, low, anchor_km, junction_km, min_wrap_km):
    """A T/Y junction has one warm arm and two distinct cold-line arms."""
    origin = np.array([low["lon"], low["lat"]])
    latitude = np.deg2rad(origin[1])
    c = _project_km(cold_line - origin, latitude)
    w = _project_km(warm_line - origin, latitude)
    cdist = np.linalg.norm(c, axis=1)
    near = int(np.argmin(cdist))
    if cdist[near] > 0.5 * anchor_km:
        return
    ca, wa = _arc_km(c), _arc_km(w)
    # A crossing well inside both fronts is not a triple point. Permit
    # limited overlap near the end given locator/gridding uncertainty.
    for warm_sign in (1, -1):
        end_dist = wa if warm_sign == 1 else wa[-1] - wa
        end_indices = np.flatnonzero(end_dist <= min(50.0, junction_km))
        endpoint_gaps = np.linalg.norm(c[None, :, :] - w[end_indices, None, :], axis=2)
        # Do not shift a physically inconsistent near-contact far along a
        # nearby branch to manufacture an admissible triple point.
        gap_limit = min(junction_km, float(np.min(endpoint_gaps)) + 25.0)
        for j, gaps in zip(end_indices, endpoint_gaps):
            for i in np.flatnonzero(gaps <= gap_limit):
                if abs(i - near) < 2:
                    continue
                triple = 0.5 * (c[i] + w[j])
                radius = np.linalg.norm(triple)
                wrap = abs(ca[i] - ca[near])
                if not min_wrap_km <= radius <= anchor_km or wrap < min_wrap_km:
                    continue
                inward = 1 if near > i else -1
                beyond_low = ca[-1] - ca[near] if inward > 0 else ca[near]
                # Do not silently drop a substantial tail past the low.
                if beyond_low > 65.0:
                    continue
                # Check the arms at both a local and a synoptic scale.
                # A warm branch that shadows an existing arm is not a
                # three-way junction even if it diverges further away.
                consistent = True
                for span in (50.0, 100.0):
                    cdir = _vector_at(c, ca, i, -inward, span)
                    back = _vector_at(c, ca, i, inward, min(wrap, span))
                    warm_dir = _vector_at(w, wa, j, warm_sign, span)
                    if cdir is None or back is None or warm_dir is None or max(
                        cdir @ warm_dir, cdir @ back, warm_dir @ back
                    ) > np.cos(np.deg2rad(25.0)):
                        consistent = False
                        break
                if not consistent:
                    continue
                score = gaps[i] + 0.5 * end_dist[j] + 0.15 * cdist[near]
                yield (float(score), int(i), int(j), near, warm_sign,
                       float(wrap), float(gaps[i]))


def _haversine_km(lon0, lat0, lon_grid, lat_grid):
    mean_lat = np.deg2rad(lat0)
    dx = (lon_grid - lon0) * EARTH_KM_PER_DEG * np.cos(mean_lat)
    dy = (lat_grid - lat0) * EARTH_KM_PER_DEG
    return np.hypot(dx, dy)


def find_low_centers(
    pressure_hpa: np.ndarray,
    longitudes: np.ndarray,
    latitudes: np.ndarray,
    *,
    min_prominence_hpa: float = 2.0,
    neighbourhood_km: float = 300.0,
) -> list[dict]:
    """Local MSLP minima that are genuine lows (prominence over the ring)."""
    if pressure_hpa is None:
        return []
    p = pressure_hpa
    ny, nx = p.shape
    if ny < 3 or nx < 3:
        return []
    # Vectorised local minima against the 8 neighbours.
    core = p[1:-1, 1:-1]
    is_min = np.isfinite(core)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            is_min &= core <= p[1 + dy:ny - 1 + dy, 1 + dx:nx - 1 + dx]
    # Box radius in grid cells that approximates the physical neighbourhood.
    mean_lat = float(np.mean(latitudes))
    dlat_km = abs(latitudes[1] - latitudes[0]) * EARTH_KM_PER_DEG
    dlon_km = abs(longitudes[1] - longitudes[0]) * EARTH_KM_PER_DEG * np.cos(
        np.deg2rad(mean_lat)
    )
    ry = max(1, int(neighbourhood_km / max(dlat_km, 1.0e-6)))
    rx = max(1, int(neighbourhood_km / max(dlon_km, 1.0e-6)))
    lows: list[dict] = []
    ys, xs = np.where(is_min)
    for iy, ix in zip(ys + 1, xs + 1):
        value = float(p[iy, ix])
        y0, y1 = max(0, iy - ry), min(ny, iy + ry + 1)
        x0, x1 = max(0, ix - rx), min(nx, ix + rx + 1)
        ring = p[y0:y1, x0:x1]
        prominence = float(np.nanmedian(ring) - value)
        if prominence >= min_prominence_hpa:
            lows.append({
                "lon": float(longitudes[ix]), "lat": float(latitudes[iy]),
                "pressure": value, "prominence": round(prominence, 2),
            })
    # Deduplicate nearby minima, keep the deepest.
    lows.sort(key=lambda low: low["pressure"])
    unique: list[dict] = []
    for low in lows:
        if all(
            _haversine_km(low["lon"], low["lat"],
                          np.array([o["lon"]]), np.array([o["lat"]]))[0]
            > neighbourhood_km * 0.6
            for o in unique
        ):
            unique.append(low)
    return unique


def detect_occlusion(
    features: list[dict],
    pressure_hpa: np.ndarray | None,
    longitudes: np.ndarray,
    latitudes: np.ndarray,
    *,
    anchor_km: float = 220.0,
    junction_km: float = 70.0,
    min_wrap_km: float = 70.0,
) -> list[dict]:
    """Relabel the wrapped segment of an occluding wave as ``occluded``.

    ``features`` is a list of dicts with keys ``coordinates`` (Nx2 lon/lat)
    and ``frontType``. Returns a list of occlusion descriptors; each has the
    index of the feature that carries the occluded segment, the point index
    range of that segment, and the anchoring low. Nothing is returned unless a
    cold and a warm front clearly meet at a triple point near a real low.
    """
    if pressure_hpa is None or len(features) < 2:
        return []
    lows = find_low_centers(pressure_hpa, longitudes, latitudes)
    if not lows:
        return []

    cold, warm = [], []
    for i, feature in enumerate(features):
        kind = feature.get("frontType")
        if kind not in ("cold", "warm"):
            continue
        line = np.asarray(feature["coordinates"], dtype=float)
        if line.ndim != 2 or line.shape[1] != 2 or len(line) < 2 or not np.isfinite(line).all():
            continue
        (cold if kind == "cold" else warm).append((i, line))
    if not cold or not warm:
        return []

    candidates = []
    for li, low in enumerate(lows):
        for ci, cold_line in cold:
            for wi, warm_line in warm:
                for score, ic, iw, near, warm_sign, wrap, gap in _junction_candidates(
                    cold_line, warm_line, low, anchor_km, junction_km, min_wrap_km
                ):
                    triple = 0.5 * (cold_line[ic] + warm_line[iw])
                    candidates.append((score, li, ci, wi, ic, iw, near, {
                        "featureIndex": ci,
                        "warmFeatureIndex": wi,
                        "warmTripleIndex": iw,
                        "warmOutwardSign": warm_sign,
                        "segment": tuple(sorted((ic, near))),
                        "tripleIndex": ic,
                        "lowIndex": near,
                        "low": low,
                        "triplePoint": np.round(triple, 3).tolist(),
                        "wrapKm": round(wrap, 0),
                        "junctionKm": round(gap, 0),
                    }))
    # Use the best admissible junction, not the first front or low listed.
    occlusions, used_lows, used_features = [], set(), set()
    for score, li, ci, wi, ic, iw, near, item in sorted(candidates, key=lambda x: x[:-1]):
        if li in used_lows or ci in used_features or wi in used_features:
            continue
        occlusions.append(item)
        used_lows.add(li)
        used_features.update((ci, wi))
    return occlusions


def _branch_pairs(branch, distances=(75.0, 115.0, 155.0)):
    """Sample both sides of the genuine branch away from the triple point."""
    branch = np.asarray(branch, dtype=float)
    if branch.ndim != 2 or len(branch) < 2:
        return np.empty((0, 2, 2))
    lon_scale = EARTH_KM_PER_DEG * np.cos(np.deg2rad(np.mean(branch[:, 1])))
    scale = np.array([lon_scale, EARTH_KM_PER_DEG])
    xy = (branch - branch[0]) * scale
    keep = np.r_[True, np.linalg.norm(np.diff(xy, axis=0), axis=1) > 0.05]
    xy = xy[keep]
    arc = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    pairs = []
    for distance in distances:
        if arc[-1] < distance + 13.0:
            continue
        def at(d):
            return np.array([np.interp(d, arc, xy[:, i]) for i in range(2)])
        tangent = at(distance + 12.0) - at(distance - 12.0)
        norm = np.linalg.norm(tangent)
        if norm < 3.0:
            continue
        normal = np.array([-tangent[1], tangent[0]]) / norm
        for offset in (45.0, 65.0):
            pairs.append((at(distance) + np.array([-1.0, 1.0])[:, None] * offset * normal)
                         / scale + branch[0])
    return np.asarray(pairs, dtype=float).reshape(-1, 2, 2)


def classify_occlusion_subtype(cold_branch, warm_branch, levels, longitudes, latitudes):
    """Diagnose the two cool reservoirs on an already-confirmed occlusion.

    Negative Δθv (behind cold minus ahead of warm) -> cold-type; positive
    -> warm-type. At equal pressure θv compares density while accounting
    for moisture. θw identifies the warm sector, but humidity alone must
    not choose the subtype. Require repeated branch samples, actual
    cross-front thermal evidence, and agreement at both 925 and 850 hPa.
    NaN terrain/missing samples remain missing; don't extrapolate. An
    opposing bulk static-stability contrast vetoes a thermal subtype.
    """
    branch_pairs = [_branch_pairs(cold_branch), _branch_pairs(warm_branch)]
    # Two cross-front offsets at the same station are corroboration, not
    # two independent observations. Use the same positions and side at
    # both levels so that vertical stability is a collocated difference.
    contrasts, support, static_delta = {}, {}, None
    status, subtype = "insufficient-collocated-support", "undetermined"
    levels_used = (925, 850)
    sampled = {}
    axes = (np.asarray(latitudes), np.asarray(longitudes))
    for level in levels_used:
        fields = levels.get(level)
        if fields is None:
            continue
        interps = [RegularGridInterpolator(axes, field, bounds_error=False) for field in fields]
        sampled[level] = [tuple(f(pairs[..., ::-1]) for f in interps) for pairs in branch_pairs]

    if len(sampled) == 2:
        reservoirs = []
        for (lower_v, lower_w), (upper_v, upper_w) in zip(sampled[925], sampled[850]):
            low_dw, mid_dw = np.diff(lower_w, axis=1)[:, 0], np.diff(upper_w, axis=1)[:, 0]
            low_dv, mid_dv = np.diff(lower_v, axis=1)[:, 0], np.diff(upper_v, axis=1)[:, 0]
            good = np.isfinite(low_dw + mid_dw + low_dv + mid_dv)
            for dw, dv in ((low_dw, low_dv), (mid_dw, mid_dv)):
                good &= (np.abs(dw) >= 0.8) & (np.sign(dw) * dv >= 0.5)
            good &= np.sign(low_dw) == np.sign(mid_dw)
            direction = np.sign(low_dw)
            if not np.any(good):
                break
            side = np.sign(np.median(direction[good]))
            if side == 0 or np.mean(direction[good] == side) < 0.75:
                break
            good &= direction == side
            stations = np.flatnonzero(good.reshape(-1, 2).any(axis=1))
            if len(stations) < 3:
                break
            cool = 0 if side > 0 else 1
            by_station = []
            for station in stations:
                offsets = np.flatnonzero(good[2 * station:2 * station + 2]) + 2 * station
                by_station.append((np.median(lower_v[offsets, cool]), np.median(upper_v[offsets, cool])))
            low_values, upper_values = np.asarray(by_station).T
            reservoirs.append((float(np.median(low_values)), float(np.median(upper_values)),
                               float(np.median(upper_values - low_values)), len(stations)))
        if len(reservoirs) == 2:
            cold_air, warm_air = reservoirs
            low, middle, static_delta = [cold_air[i] - warm_air[i] for i in range(3)]
            contrasts = {"925": round(low, 2), "850": round(middle, 2)}
            support = {str(level): [cold_air[3], warm_air[3]] for level in levels_used}
            status = "weak-or-conflicting-density-contrast"
            if abs(low) >= 1.0 and abs(middle) >= 0.65 and low * middle > 0:
                # Rearward/cold-type structure is favored when the cold
                # branch's cool reservoir is more stable. A clear conflict
                # vetoes the thermal label; a neutral layer cannot vote.
                # This is a bulk proxy, not a reconstruction of surface tilt.
                if np.sign(low) * static_delta > 1.0:
                    status = "conflicting-bulk-static-stability"
                else:
                    status = "density-and-no-stability-conflict"
                    subtype = "cold-type" if low < 0 else "warm-type"
    return {"subtype": subtype, "temperatureContrastK": contrasts,
            "supportStations": support, "stabilityContrastThetaVK": (
                round(static_delta, 2) if static_delta is not None else None
            ), "subtypeStatus": status,
            "subtypeMethod": "collocated-theta-v-925-850-with-static-stability-veto"}


def _tracked_arc(lines, junctions, hours):
    """Use two time intervals and two tracked cues; reject growing/turning arcs."""
    lon_scale = EARTH_KM_PER_DEG * np.cos(np.deg2rad(np.mean(np.asarray(junctions)[:, 1])))
    scale = np.array([lon_scale, EARTH_KM_PER_DEG])
    centres, lengths = [], []
    for line in lines:
        xy = np.asarray(line, dtype=float) * scale
        arc = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
        lengths.append(arc[-1])
        centres.append(np.array([np.mean(np.interp(np.linspace(0, arc[-1], 21), arc, xy[:, i]))
                                 for i in range(2)]))
    if min(lengths) < 70.0 or max(lengths) > 1.65 * min(lengths):
        return None
    dt = np.diff(hours)[:, None]
    rates = np.concatenate((np.diff(centres, axis=0) / dt,
                            np.diff(np.asarray(junctions) * scale, axis=0) / dt))
    speed = np.linalg.norm(rates, axis=1)
    if np.min(speed) < 4.0 or np.max(speed) > 100.0 or np.max(speed) > 2.5 * np.min(speed):
        return None
    directions = rates / speed[:, None]
    if np.min(directions @ directions.T) < np.cos(np.deg2rad(50)):
        return None
    east, north = np.median(rates, axis=0)
    return {
        "bearingDeg": round(float(np.rad2deg(np.arctan2(east, north))) % 360.0, 1) % 360.0,
        "speedKmh": round(float(np.hypot(east, north)), 1),
        "method": "wrapped-arc-and-triple-point-consensus",
    }


def attach_occlusion_motion(by_hour):
    """Estimate translation from the wrapped arc itself, not its cold parent."""
    groups = {}
    for hour, entries in by_hour.items():
        for coordinates, props in entries:
            if props.get("frontType") != "occluded" or props.get("interpolated"):
                continue
            occ = props.get("occlusion") or {}
            key = (props.get("trackId"), occ.get("coldTrackId"), occ.get("warmTrackId"))
            if any(not isinstance(item, int) or item < 0 for item in key) or "triplePoint" not in occ:
                continue
            groups.setdefault(key, {}).setdefault(hour, []).append((coordinates, occ))
    for group in groups.values():
        hours = sorted(group)
        for previous, current, following in zip(hours, hours[1:], hours[2:]):
            keys = (previous, current, following)
            if current - previous > 3 or following - current > 3 or any(len(group[k]) != 1 for k in keys):
                continue
            lines, metadata = zip(*(group[k][0] for k in keys))
            motion = _tracked_arc(lines, [item["triplePoint"] for item in metadata], keys)
            if motion is not None:
                metadata[1]["motion"] = motion
