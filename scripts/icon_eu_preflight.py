"""Skip only a scheduled export whose complete DWD cycle is already published."""
from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import json
import os
import subprocess


def same_complete_snapshot(rows, entries, qc, run, hours, cadence, front_hours, version):
    """Check all forecast/catalog files and native frontal QC without downloading data."""
    start = datetime.strptime(run, "%Y%m%d%H").replace(tzinfo=timezone.utc)
    iso = lambda t: t.strftime("%Y-%m-%dT%H:00:00Z")
    prefix = f"runs/{run}-h{hours}-fronts-v{version}"
    terrain = f"{prefix}/downscaling_terrain.json.gz"
    front_qc = f"{prefix}/front_qc.json"
    if not isinstance(rows, list) or len(rows) != hours // cadence + 1:
        return False
    required = {terrain, front_qc}
    for hour, row in zip(range(0, hours + 1, cadence), rows):
        if not isinstance(row, dict):
            return False
        step, upper = f"{prefix}/step_{hour}.bin.gz", f"{prefix}/upper_{hour}.json.gz"
        if (row.get("model") != "ICON-EU" or row.get("runTime") != iso(start)
                or row.get("validTime") != iso(start + timedelta(hours=hour))
                or row.get("leadHours") != hour or row.get("file") != step
                or row.get("upperFile") != upper or row.get("terrainFile") != terrain
                or row.get("frontDataVersion") != version
                or row.get("frontMaxLeadHours") != front_hours
                or row.get("hasFronts") is not (hour <= front_hours)
                or row.get("frontQcFile") != front_qc):
            return False
        required.update((step, upper))
        if row.get("storm") is True:
            storm = f"{prefix}/storm_{hour}.json.gz"
            if row.get("stormFile") != storm:
                return False
            required.add(storm)
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        return False
    actual = {e.get("path") for e in entries if e.get("type") == "file"
              and isinstance(e.get("size"), int) and e["size"] > 0}
    if not {f"data_weather_eu/{p}" for p in required} <= actual:
        return False
    if not isinstance(qc, dict) or qc.get("model") != "ICON-EU" or qc.get("runTime") != iso(start):
        return False
    summary = qc.get("analysisSummary")
    return (isinstance(summary, dict) and summary.get("hours") == front_hours + 1
            and summary.get("detectionErrors") == 0)


def api(repo, suffix):
    return json.loads(subprocess.run(
        ["gh", "api", f"repos/{repo}/{suffix}"], check=True, capture_output=True,
        text=True, timeout=30
    ).stdout)


def contents(repo, path, sha):
    result = api(repo, f"contents/data_weather_eu/{path}?ref={sha}")
    return json.loads(base64.b64decode(result["content"]))


def published_snapshot(repo, run, hours, cadence, front_hours, version):
    # Pin all checks to one immutable branch snapshot.
    sha = api(repo, "git/ref/heads/icon-eu-data")["object"]["sha"]
    rows = contents(repo, "catalog.json", sha)
    if not isinstance(rows, list) or not rows or rows[0].get("runTime") != datetime.strptime(
            run, "%Y%m%d%H").strftime("%Y-%m-%dT%H:00:00Z"):
        return False
    prefix = f"runs/{run}-h{hours}-fronts-v{version}"
    entries = api(repo, f"contents/data_weather_eu/{prefix}?ref={sha}")
    qc = contents(repo, f"{prefix}/front_qc.json", sha)
    return same_complete_snapshot(rows, entries, qc, run, hours, cadence, front_hours, version)


def plan(resolve, check):
    """Resolve the source once; a failed catalog check must not suppress export."""
    run = resolve()
    try:
        already = bool(check(run))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError) as exc:
        # Do not expose credentials or unrestricted API response contents in logs.
        print(f"Preflight catalogo non verificabile ({type(exc).__name__}); esporto normalmente.")
        already = False
    return run, already


def main():
    from process_icon_eu_maps import (
        CADENCE, MAX_HOURS, FRONT_MAX_HOURS, FRONT_DATA_VERSION, latest_run,
    )
    run, already = plan(
        lambda: latest_run(datetime.now(timezone.utc), MAX_HOURS),
        lambda run: published_snapshot(os.environ["GITHUB_REPOSITORY"], run,
                                       MAX_HOURS, CADENCE, FRONT_MAX_HOURS, FRONT_DATA_VERSION),
    )
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print(f"run={run}\ngia_pubblicato={str(already).lower()}", file=output)
    if already:
        print(f"Ciclo ICON-EU {run} già pubblicato e completo; nessuna esportazione duplicata.")


if __name__ == "__main__":
    main()
