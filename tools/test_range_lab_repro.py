#!/usr/bin/env python3
"""Reproduction of the #37 sweep's config A through the CLI (slow; kept out of the per-mutant set).
Config A: --k 8 --alpha 0.3 --eps 0.15 --prior-steep 4 --bluff 0.33 --postflop-only, on overnight
sessions 11 and 12 (2,000 hands): river mean log score must be above 0."""
import gzip
import json
import pathlib
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
TOOL = HERE / "range_lab.py"


def run_flags(d, flags, name, logs):
    out = pathlib.Path(d) / name
    r = subprocess.run([sys.executable, str(TOOL), *map(str, logs), "--out", str(out), *flags],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout, json.loads(out.read_text())["streets"]


def test_reproduce_config_a_river_log_score_positive():
    night = HERE.parent / "results" / "slumbot-logs" / "2026-11-27-night"
    with tempfile.TemporaryDirectory() as d:
        logs = []
        for n in (11, 12):
            p = pathlib.Path(d) / f"session-{n}.jsonl"
            p.write_bytes(gzip.decompress((night / f"session-{n}.jsonl.gz").read_bytes()))
            logs.append(p)
        t0 = time.time()
        _, st = run_flags(d, ["--k", "8", "--alpha", "0.3", "--eps", "0.15", "--prior-steep", "4",
                              "--bluff", "0.33", "--postflop-only"], "a.json", logs)
        print("config A runtime s:", round(time.time() - t0, 1))
    assert st["river"]["n"] > 100
    assert st["river"]["mean_log_score"] > 0
