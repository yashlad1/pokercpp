#!/usr/bin/env python3
"""Black-box test for tools/slumbot_ci.sh running several sessions (issue #197).

The per-session command is a stub (SLUMBOT_SESSION_CMD), so nothing reaches Slumbot.
The engine build and the build_info check are real. The proxy is a closed port.
"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "slumbot_ci.sh"
PROXY = "http://127.0.0.1:9"
N = 4  # fake hands per session
SEED = 7

STUB = '''
import argparse, json, os, sys
p = argparse.ArgumentParser()
p.add_argument("--hero"); p.add_argument("--hands", type=int); p.add_argument("--sims")
p.add_argument("--seed", type=int); p.add_argument("--log")
a = p.parse_args()
with open(os.environ["STUB_CALLS"], "a") as f:
    f.write(json.dumps(vars(a)) + "\\n")
n = int(os.environ.get("STUB_N", "4"))
with open(a.log, "w") as f:
    if os.environ.get("STUB_BAD_LOG"):
        f.write("not json\\n")
    for i in range(0 if os.environ.get("STUB_BAD_LOG") else n):
        w = 100 if i % 2 == 0 else -100
        f.write(json.dumps({"action": "b200c/kk/kk/kk", "client_pos": i % 2,
            "hole": ["9c", "5c"], "bot_hole": ["Jc", "Tc"], "board": ["7c", "6h", "5s", "Qh", "9d"],
            "decisions": [{"street": 0, "pot": 300, "to_call": 100, "sent": "c", "action": "call",
                           "amount": 0, "equity": 0.5, "range": 0.45, "bluff": False}],
            "winnings": w, "expected": w, "showdown": True}) + "\\n")
print(f"hands played: {n}")
fail = os.environ.get("STUB_FAIL_SESSION")
sys.exit(1 if fail and a.seed % 100 == int(fail) else 0)
'''


class SlumbotCi(unittest.TestCase):
    def run_ci(self, sessions=None, fail=None, bad_log=False):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        t = pathlib.Path(tmp.name)
        (t / "stub.py").write_text(STUB)
        out = t / "out"
        env = dict(os.environ, PY=sys.executable, https_proxy=PROXY, HTTPS_PROXY=PROXY,
                   SLUMBOT_SESSION_CMD=f"{sys.executable} {t / 'stub.py'}",
                   STUB_CALLS=str(t / "calls.jsonl"), STUB_N=str(N))
        if bad_log:
            env["STUB_BAD_LOG"] = "1"
        if fail:
            env["STUB_FAIL_SESSION"] = str(fail)
        cmd = ["bash", str(SCRIPT), str(out), "10", "50", str(SEED)] + ([str(sessions)] if sessions else [])
        r = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, timeout=900)
        calls = []
        if (t / "calls.jsonl").exists():
            calls = [json.loads(l) for l in (t / "calls.jsonl").read_text().splitlines()]
        return r, out, calls

    def test_a_three_sessions(self):
        r, out, calls = self.run_ci(3)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for i in ("01", "02", "03"):
            for name in (f"session-{i}.jsonl", f"run-{i}.txt", f"report-{i}.txt"):
                self.assertTrue((out / name).exists(), name)
        self.assertTrue((out / "report.txt").exists())
        self.assertEqual([c["seed"] for c in calls], [SEED * 100 + 1, SEED * 100 + 2, SEED * 100 + 3])
        self.assertTrue(all(c["hero"] == "bot" and c["hands"] == 10 and str(c["sims"]) == "50" for c in calls))

    def test_b_failing_session_stops_the_rest(self):
        r, out, calls = self.run_ci(3, fail=2)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual([c["seed"] for c in calls], [SEED * 100 + 1, SEED * 100 + 2])
        self.assertFalse((out / "session-03.jsonl").exists())
        for i in ("01", "02"):
            self.assertTrue((out / f"report-{i}.txt").exists(), i)
        self.assertTrue((out / "report.txt").exists())

    def test_c_sessions_omitted_is_one(self):
        r, out, calls = self.run_ci()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual([c["seed"] for c in calls], [SEED * 100 + 1])
        self.assertTrue((out / "session-01.jsonl").exists())
        self.assertFalse((out / "session-02.jsonl").exists())

    def test_d_report_covers_all_sessions(self):
        r, out, _ = self.run_ci(3)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"hands {3 * N},", (out / "report.txt").read_text())
        self.assertIn(f"hands {N},", (out / "report-02.txt").read_text())

    def test_e_failed_report_makes_the_run_red(self):
        r, out, calls = self.run_ci(1, bad_log=True)  # the session exits 0, its log is unparseable
        self.assertEqual([c["seed"] for c in calls], [SEED * 100 + 1])
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
