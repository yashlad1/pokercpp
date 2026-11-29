#!/usr/bin/env python3
"""Black-box test for tools/mutants/run.py --check-catalogue (issue #199).

Every catalogue entry's `find` must occur exactly once in its `file`. A temp git
repo with a one-file target and a crafted catalogue stands in for the real repo.
"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUN = ROOT / "tools" / "mutants" / "run.py"
TARGET = "alpha = 1\nbeta = 2\nbeta = 2\n"


def entry(id_, find):
    return {"id": id_, "file": "t.py", "find": find, "replace": "x", "what": "w",
            "expect": ["t"], "why_survives": ""}


class CheckCatalogue(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.tmp.name)
        (self.dir / "t.py").write_text(TARGET)
        for cmd in (["init", "-q"], ["add", "t.py"],
                    ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
            subprocess.run(["git", *cmd], cwd=self.dir, check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def catalogue(self, entries):
        path = self.dir / "cat.json"
        path.write_text(json.dumps(entries))
        return path

    def run_tool(self, entries, *flags, timeout=60):
        cat = self.catalogue(entries)
        env = dict(os.environ, PY=sys.executable)
        try:
            return subprocess.run([sys.executable, str(RUN), *flags, "--catalogue", str(cat)],
                                  cwd=self.dir, env=env, capture_output=True, text=True,
                                  timeout=timeout)
        except subprocess.TimeoutExpired:
            self.fail(f"run.py did not finish within {timeout}s")

    def test_zero_matches(self):
        r = self.run_tool([entry("OK1", "alpha = 1"), entry("GONE7", "nowhere = 9")],
                          "--check-catalogue", timeout=30)
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 1, out)
        self.assertIn("GONE7", out)
        self.assertRegex(out, r"GONE7.*\b0\b")
        self.assertNotIn("OK1", out)

    def test_two_matches(self):
        r = self.run_tool([entry("OK1", "alpha = 1"), entry("TWICE8", "beta = 2")],
                          "--check-catalogue", timeout=30)
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 1, out)
        self.assertIn("TWICE8", out)
        self.assertRegex(out, r"TWICE8.*\b2\b")
        self.assertNotIn("OK1", out)

    def test_all_match_once(self):
        r = self.run_tool([entry("A1", "alpha = 1"), entry("A2", "beta = 2\nbeta = 2")],
                          "--check-catalogue", timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_real_catalogue_passes(self):
        r = subprocess.run([sys.executable, str(RUN), "--check-catalogue"], cwd=ROOT,
                           env=dict(os.environ, PY=sys.executable),
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_normal_run_stops_before_baseline(self):
        r = self.run_tool([entry("GONE7", "nowhere = 9")], timeout=60)
        out = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, out)
        self.assertIn("GONE7", out)
        self.assertNotIn("baseline:", out)

    def test_reads_committed_not_working_tree_missing_at_head(self):
        (self.dir / "t.py").write_text(TARGET + "gamma = 3\n")  # uncommitted
        r = self.run_tool([entry("HEADGONE9", "gamma = 3")], "--check-catalogue", timeout=30)
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 1, out)
        self.assertIn("HEADGONE9", out)

    def test_reads_committed_not_working_tree_present_at_head(self):
        (self.dir / "t.py").write_text(TARGET + "gamma = 3\n")
        for cmd in (["add", "t.py"],
                    ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "y"]):
            subprocess.run(["git", *cmd], cwd=self.dir, check=True)
        (self.dir / "t.py").write_text(TARGET)  # uncommitted removal
        r = self.run_tool([entry("HEADOK9", "gamma = 3")], "--check-catalogue", timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
