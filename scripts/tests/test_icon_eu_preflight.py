import copy
from datetime import datetime, timedelta
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import icon_eu_preflight as pre

RUN = "2026122406"
PREFIX = f"runs/{RUN}-h120-fronts-v2"


def fixture():
    rows, entries = [], []
    start = datetime.strptime(RUN, "%Y%m%d%H")
    fmt = "%Y-%m-%dT%H:00:00Z"
    terrain = f"{PREFIX}/downscaling_terrain.json.gz"
    front_qc = f"{PREFIX}/front_qc.json"
    files = [terrain, front_qc]
    for h in range(0, 121, 3):
        step, upper = f"{PREFIX}/step_{h}.bin.gz", f"{PREFIX}/upper_{h}.json.gz"
        rows.append(dict(model="ICON-EU", runTime=start.strftime(fmt),
                         validTime=(start + timedelta(hours=h)).strftime(fmt),
                         leadHours=h, file=step, upperFile=upper, terrainFile=terrain,
                         frontDataVersion=2, frontMaxLeadHours=78, hasFronts=h <= 78,
                         frontQcFile=front_qc, storm=h == 3))
        files.extend((step, upper))
        if h == 3:
            rows[-1]["stormFile"] = f"{PREFIX}/storm_3.json.gz"
            files.append(rows[-1]["stormFile"])
    entries = [dict(path=f"data_weather_eu/{f}", type="file", size=100) for f in files]
    qc = dict(model="ICON-EU", runTime=start.strftime(fmt),
              analysisSummary=dict(hours=79, detectionErrors=0))
    return rows, entries, qc


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.rows, self.entries, self.qc = fixture()

    def complete(self, run=RUN, version=2):
        return pre.same_complete_snapshot(self.rows, self.entries, self.qc, run, 120, 3, 78, version)

    def test_equal_complete_skips(self):
        self.assertTrue(self.complete())

    def test_newer_source_does_not_skip(self):
        self.assertFalse(self.complete("2026122412"))

    def test_new_format_does_not_skip(self):
        self.assertFalse(self.complete(version=3))

    def test_catalog_incomplete(self):
        self.rows.pop()
        self.assertFalse(self.complete())

    def test_wrong_validity_model_file_or_fronts(self):
        for key, bad in [("validTime", "2026-12-24T05:00:00Z"),
                         ("model", "ICON-2I"), ("file", "other"),
                         ("hasFronts", False), ("frontQcFile", "stale")]:
            with self.subTest(key=key):
                previous = self.rows[0][key]
                self.rows[0][key] = bad
                self.assertFalse(self.complete())
                self.rows[0][key] = previous

    def test_absence_or_empty_snapshot_file(self):
        for name in ("step_120.bin.gz", "upper_78.json.gz", "storm_3.json.gz",
                     "downscaling_terrain.json.gz", "front_qc.json"):
            with self.subTest(name=name):
                entries = self.entries
                self.entries = [e for e in entries if not e["path"].endswith(name)]
                self.assertFalse(self.complete())
                self.entries = copy.deepcopy(entries)
                next(e for e in self.entries if e["path"].endswith(name))["size"] = 0
                self.assertFalse(self.complete())
                self.entries = entries

    def test_wrong_front_qc(self):
        self.qc["analysisSummary"]["hours"] = 78
        self.assertFalse(self.complete())
        self.qc["analysisSummary"]["hours"] = 79
        self.qc["analysisSummary"]["detectionErrors"] = 1
        self.assertFalse(self.complete())

    def test_plan_resolves_once(self):
        for existing in (True, False):
            with self.subTest(existing=existing):
                resolve, check = Mock(return_value=RUN), Mock(return_value=existing)
                self.assertEqual(pre.plan(resolve, check), (RUN, existing))
                resolve.assert_called_once_with()
                check.assert_called_once_with(RUN)

    def test_failed_catalog_checks_do_not_skip(self):
        for error in (ValueError("invalid JSON"), KeyError("missing"),
                      subprocess.TimeoutExpired("gh", 30), subprocess.CalledProcessError(1, "gh")):
            resolve, check = Mock(return_value=RUN), Mock(side_effect=error)
            self.assertEqual(pre.plan(resolve, check), (RUN, False))
            resolve.assert_called_once_with()

    def test_missing_source_still_fails(self):
        check = Mock()
        with self.assertRaises(RuntimeError):
            pre.plan(Mock(side_effect=RuntimeError("no run")), check)
        check.assert_not_called()

    def test_api_checks_use_one_snapshot(self):
        repo, sha = "owner/repo", "a" * 40
        with patch.object(pre, "api", side_effect=[{"object": {"sha": sha}}, self.entries]) as api, \
                patch.object(pre, "contents", side_effect=[self.rows, self.qc]) as contents:
            self.assertTrue(pre.published_snapshot(repo, RUN, 120, 3, 78, 2))
            self.assertEqual(api.call_args_list[1].args[1],
                             f"contents/data_weather_eu/{PREFIX}?ref={sha}")
            self.assertEqual([x.args[2] for x in contents.call_args_list], [sha, sha])

    def test_new_source_does_not_read_old_payload(self):
        with patch.object(pre, "api", return_value={"object": {"sha": "a" * 40}}) as api, \
                patch.object(pre, "contents", return_value=self.rows) as contents:
            self.assertFalse(pre.published_snapshot("owner/repo", "2026122412", 120, 3, 78, 2))
            self.assertEqual(api.call_count, 1)
            self.assertEqual(contents.call_count, 1)


if __name__ == "__main__":
    unittest.main()
