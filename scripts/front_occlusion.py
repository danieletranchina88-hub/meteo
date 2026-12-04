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


def _min_pair_distance_km(line_a: np.ndarray, line_b: np.ndarray):
    """Closest approach between two lon/lat lines: (km, index_a, index_b)."""
    mean_lat = np.deg2rad(float(np.mean(
        np.concatenate((line_a[:, 1], line_b[:, 1]))
    )))
    a = _project_km(line_a, mean_lat)
    b = _project_km(line_b, mean_lat)
    dist = np.hypot(a[:, None, 0] - b[None, :, 0], a[:, None, 1] - b[None, :, 1])
    i, j = np.unravel_index(int(np.argmin(dist)), dist.shape)
    return float(dist[i, j]), int(i), int(j)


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
    junction_km: float = 170.0,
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

    cold = [(i, np.asarray(f["coordinates"], dtype=float))
            for i, f in enumerate(features) if f.get("frontType") == "cold"]
    warm = [(i, np.asarray(f["coordinates"], dtype=float))
            for i, f in enumerate(features) if f.get("frontType") == "warm"]
    if not cold or not warm:
        return []

    occlusions: list[dict] = []
    used_features: set[int] = set()
    for low in lows:
        lon0, lat0 = low["lon"], low["lat"]
        # A front is anchored to the low if any of its points is within
        # anchor_km of the centre.
        def anchored(line):
            return np.min(_haversine_km(lon0, lat0, line[:, 0], line[:, 1])) <= anchor_km

        cold_here = [(i, ln) for i, ln in cold if anchored(ln) and i not in used_features]
        warm_here = [(i, ln) for i, ln in warm if anchored(ln) and i not in used_features]
        if not cold_here or not warm_here:
            continue

        for ci, cold_line in cold_here:
            for wi, warm_line in warm_here:
                gap_km, ic, iw = _min_pair_distance_km(cold_line, warm_line)
                if gap_km > junction_km:
                    continue
                triple = 0.5 * (cold_line[ic] + warm_line[iw])
                # Occlusion, not an open wave: the triple point must be
                # displaced OUT from the low, with the cold front wrapping from
                # the triple point back to the low centre. In an open wave both
                # fronts start at the low and there is no wrapped branch.
                triple_low_km = float(_haversine_km(
                    lon0, lat0, np.array([triple[0]]), np.array([triple[1]])
                )[0])
                if not (min_wrap_km <= triple_low_km <= anchor_km):
                    continue
                d_low = _haversine_km(lon0, lat0, cold_line[:, 0], cold_line[:, 1])
                near_low_idx = int(np.argmin(d_low))
                if float(d_low[near_low_idx]) > junction_km:
                    continue  # the cold front does not actually reach the low
                lo, hi = sorted((ic, near_low_idx))
                if hi - lo < 2:
                    continue  # wrapped branch too short to draw
                wrap_km = float(np.sum(np.hypot(*np.diff(
                    _project_km(cold_line[lo:hi + 1],
                                np.deg2rad(lat0)), axis=0).T)))
                if wrap_km < min_wrap_km:
                    continue
                occlusions.append({
                    "featureIndex": ci,
                    "warmFeatureIndex": wi,
                    "warmTripleIndex": iw,
                    "segment": (lo, hi),
                    "tripleIndex": ic,
                    "lowIndex": near_low_idx,
                    "low": low,
                    "triplePoint": [round(float(triple[0]), 3),
                                    round(float(triple[1]), 3)],
                    "wrapKm": round(wrap_km, 0),
                    "junctionKm": round(gap_km, 0),
                })
                used_features.add(ci)
                break
            if ci in used_features:
                break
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
    NaN terrain/missing samples remain missing; don't extrapolate.
    """
    branch_pairs = [_branch_pairs(cold_branch), _branch_pairs(warm_branch)]
    contrasts, support = {}, {}
    for level in (925, 850):
        fields = levels.get(level)
        if fields is None:
            continue
        # The interpolator takes latitude first; NaN corners are deliberately
        # not used for a cross-front sample.
        axes = (np.asarray(latitudes), np.asarray(longitudes))
        sample_v = RegularGridInterpolator(axes, fields[0], bounds_error=False)
        sample_w = RegularGridInterpolator(axes, fields[1], bounds_error=False)
        reservoirs = []
        for pairs in branch_pairs:
            if len(pairs) < 4:
                break
            v, w = sample_v(pairs[..., ::-1]), sample_w(pairs[..., ::-1])
            finite = np.isfinite(v).all(axis=1) & np.isfinite(w).all(axis=1)
            direction = np.sign(w[:, 1] - w[:, 0])
            meaningful = finite & (np.abs(w[:, 1] - w[:, 0]) >= 0.8)
            signs = direction[meaningful]
            if len(signs) < 4:
                break
            side = np.sign(np.median(signs))
            if side == 0 or np.mean(signs == side) < 0.75:
                break
            warm_side = 1 if side > 0 else 0
            cool_side = 1 - warm_side
            evidenced = meaningful & (direction == side) & (v[:, warm_side] - v[:, cool_side] >= 0.5)
            if np.count_nonzero(evidenced) < 4:
                break
            reservoirs.append((float(np.median(v[evidenced, cool_side])),
                               int(np.count_nonzero(evidenced))))
        if len(reservoirs) == 2:
            contrasts[str(level)] = round(reservoirs[0][0] - reservoirs[1][0], 2)
            support[str(level)] = [s for _, s in reservoirs]

    low, middle = contrasts.get("925"), contrasts.get("850")
    subtype = "undetermined"
    if low is not None and middle is not None and abs(low) >= 1.0 and abs(middle) >= 0.65 and low * middle > 0:
        subtype = "cold-type" if low < 0 else "warm-type"
    return {"subtype": subtype, "temperatureContrastK": contrasts,
            "supportPairs": support, "subtypeMethod": "theta-v-reservoirs-925-850-with-theta-w-sector"}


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
