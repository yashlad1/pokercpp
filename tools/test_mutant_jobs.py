#!/usr/bin/env python3
"""Black-box test for tools/mutants/run.py --jobs N (issue #203, step 0).

--jobs N runs N mutants at once; the result lines and the matrix must equal
--jobs 1, in catalogue order. D3, D4 and D5 (chipzen/decide.h) are killed by
the decide_properties make suite, which needs no engine build.

The runs go in a throwaway local clone of HEAD: run.py refuses to continue when
another run (a mutation run elsewhere on the machine) adds or removes worktrees
in the same repo, so a shared repo would make this test flaky.

Takes about 2 minutes (two 3-mutant runs, about 40 s each).
"""
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUN = ROOT / "tools" / "mutants" / "run.py"
IDS = ["D3", "D4", "D5"]
SUITE = "decide_properties"


class MutantJobs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.repo = pathlib.Path(cls.tmp.name) / "repo"
        subprocess.run(["git", "clone", "-q", "--local", str(ROOT), str(cls.repo)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_tool(self, *args, timeout=300):
        env = dict(os.environ, PY=os.environ.get("PY", sys.executable))
        try:
            return subprocess.run([sys.executable, str(RUN), *args], cwd=self.repo, env=env,
                                  capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            self.fail(f"run.py {args} did not finish within {timeout}s")

    def run_selected(self, jobs, out):
        r = self.run_tool("--only", ",".join(IDS), "--tests", SUITE,
                          "--jobs", str(jobs), "--out", str(out))
        text = r.stdout + r.stderr
        self.assertEqual(r.returncode, 0, text)
        lines = [l for l in r.stdout.splitlines() if re.match(rf"({'|'.join(IDS)}): ", l)]
        md = (out / "matrix.md").read_text().splitlines()[1:]  # first line holds the wall time
        data = json.loads((out / "matrix.json").read_text())
        data.pop("wall_seconds")
        return lines, md, data

    def test_jobs2_matches_jobs1(self):
        base = pathlib.Path(self.tmp.name)
        one = self.run_selected(1, base / "out1")
        two = self.run_selected(2, base / "out2")
        self.assertEqual([l.split(":")[0] for l in one[0]], IDS)  # catalogue order, one line each
        self.assertTrue(all(l.endswith(" ok") for l in one[0]), one[0])  # the runs really killed
        self.assertEqual(two[0], one[0])
        self.assertEqual(two[1], one[1])
        self.assertEqual(two[2], one[2])

    def test_jobs_below_one_rejected_before_any_work(self):
        # control: the flag itself is accepted, so the rejections below are about the value
        r = self.run_tool("--check-catalogue", "--jobs", "1", timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for bad in ("0", "-1"):
            r = self.run_tool("--only", IDS[0], "--tests", SUITE, "--jobs", bad, timeout=60)
            text = r.stdout + r.stderr
            self.assertNotEqual(r.returncode, 0, f"--jobs {bad}: {text}")
            self.assertNotIn("unrecognized", text)
            self.assertNotIn("base commit", text)  # nothing started
            self.assertNotIn("baseline", text)


if __name__ == "__main__":
    unittest.main()
