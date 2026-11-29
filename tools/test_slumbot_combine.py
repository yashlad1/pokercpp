#!/usr/bin/env python3
"""Black-box tests for tools/slumbot_combine.sh and the parallel Slumbot workflow (issue #201).

CLI: PY=python tools/slumbot_combine.sh SHARDS_DIR OUT_DIR
  OUT_DIR/report.txt  = slumbot_report.py over SHARDS_DIR/*/session-*.jsonl, sorted path order
  OUT_DIR/summary.md  = one line per shard dir (name, its hands, its bb/100), then the first
                        12 lines of the combined report
  exit non-zero when no session log is found.
No network: the shard dirs are stubs built from tools/test_slumbot_report.py's hand records.
"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import test_slumbot_report as fx  # noqa: E402  (fixtures: LOG_A, LOG_B)

REPORT = ROOT / "tools" / "slumbot_report.py"
COMBINE = ROOT / "tools" / "slumbot_combine.sh"
WORKFLOW = ROOT / ".github" / "workflows" / "slumbot.yml"


def report_of(*logs):
    r = subprocess.run([sys.executable, str(REPORT), *map(str, logs)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def make_shards(base):
    """alpha: session-01 (LOG_A) + session-02 (LOG_B); beta: session-01 (LOG_B).
    Each shard also gets its own report.txt and a stray report-01.txt, as slumbot_ci.sh writes."""
    shards = pathlib.Path(base) / "shards"
    plan = {"alpha": [fx.LOG_A, fx.LOG_B], "beta": [fx.LOG_B]}
    for name, logs in plan.items():
        d = shards / name
        d.mkdir(parents=True)
        paths = [fx.write(d, f"session-{i:02d}.jsonl", h) for i, h in enumerate(logs, 1)]
        (d / "report.txt").write_text(report_of(*paths))
        (d / "report-01.txt").write_text(report_of(paths[0]))
    return shards


def combine(shards, out):
    assert COMBINE.exists(), f"{COMBINE} does not exist"
    env = dict(os.environ, PY=sys.executable)
    return subprocess.run([str(COMBINE), str(shards), str(out)], capture_output=True, text=True,
                          cwd=ROOT, env=env)


def test_combine_report_is_byte_identical():
    with tempfile.TemporaryDirectory() as d:
        shards, out = make_shards(d), pathlib.Path(d) / "out"
        r = combine(shards, out)
        assert r.returncode == 0, r.stdout + r.stderr
        logs = sorted(shards.glob("*/session-*.jsonl"))
        assert len(logs) == 3
        assert (out / "report.txt").read_bytes() == report_of(*logs).encode()


def test_combine_summary_one_line_per_shard_then_headline():
    with tempfile.TemporaryDirectory() as d:
        shards, out = make_shards(d), pathlib.Path(d) / "out"
        r = combine(shards, out)
        assert r.returncode == 0, r.stdout + r.stderr
        summary = (out / "summary.md").read_text()
        lines = summary.splitlines()
        # alpha: 11 hands, +... from its own report; beta: 6 hands. Values come from the shard's report.txt.
        for name in ("alpha", "beta"):
            own = (shards / name / "report.txt").read_text().splitlines()
            hands = next(l for l in own if l.startswith("hands")).split()[1].rstrip(",")
            bb = next(l for l in own if l.startswith("bb/100")).split()[1]
            hits = [l for l in lines if name in l]
            assert len(hits) == 1, f"{name}: {len(hits)} summary lines {hits}"
            assert re.search(rf"hands\s+{hands}\b", hits[0]), (name, hits[0])
            assert "bb/100" in hits[0] and bb in hits[0], (name, hits[0])
        head = (out / "report.txt").read_text().splitlines()[:12]
        idx = [i for i in range(len(lines) - 11) if lines[i:i + 12] == head]
        assert idx, "first 12 lines of the combined report not found contiguously in summary.md"
        assert idx[0] > max(i for i, l in enumerate(lines) if "alpha" in l or "beta" in l), \
            "combined headline must follow the shard lines"


def test_combine_empty_input_exits_nonzero():
    with tempfile.TemporaryDirectory() as d:
        shards = pathlib.Path(d) / "shards"
        (shards / "alpha").mkdir(parents=True)
        (shards / "alpha" / "report.txt").write_text("hands 0, chips 0\n")  # no session log
        r = combine(shards, pathlib.Path(d) / "out")
        assert r.returncode != 0, r.stdout + r.stderr
        assert r.returncode != 127, "script not runnable: " + r.stderr


def load_workflow():
    """Workflow as a dict via Ruby's YAML, or None when ruby is missing."""
    if not shutil.which("ruby"):
        return None
    r = subprocess.run(["ruby", "-ryaml", "-rjson", "-e", "puts JSON.generate(YAML.load_file(ARGV[0]))",
                        str(WORKFLOW)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_workflow_parallel_input_is_choice_1_to_4_default_1():
    text = WORKFLOW.read_text()
    wf = load_workflow()
    if wf is None:
        m = re.search(r"^\s+parallel:\n((?:\s{8,}.*\n)+)", text, re.M)
        assert m, "no parallel input"
        block = m.group(1)
        assert re.search(r"type:\s*choice", block)
        assert re.findall(r"-\s*'?(\d)'?\s*$", block, re.M) == ["1", "2", "3", "4"]
        assert re.search(r"default:\s*'?1'?\s*$", block, re.M)
        return
    on = wf.get("on", wf.get("true"))  # YAML 1.1 reads `on` as true
    inp = on["workflow_dispatch"]["inputs"].get("parallel")
    assert inp, "workflow_dispatch has no `parallel` input"
    assert inp.get("type") == "choice", inp
    assert [str(o) for o in inp["options"]] == ["1", "2", "3", "4"], inp
    assert str(inp["default"]) == "1", inp


def test_workflow_seed_arithmetic():
    assert re.search(r"SEED=\$\(\(\s*\$?RUN_NUMBER\s*\*\s*100\s*\+\s*\$?SHARD\s*\)\)", WORKFLOW.read_text()), \
        "no `SEED=$(( RUN_NUMBER * 100 + SHARD ))` in the workflow"


def test_workflow_combine_job_needs_shards_and_always_runs():
    text = WORKFLOW.read_text()
    wf = load_workflow()
    if wf is None:
        assert "tools/slumbot_combine.sh" in text, "no combine step"
        assert re.search(r"^\s+needs:", text, re.M) and re.search(r"if:\s*(\$\{\{\s*)?always\(\)", text)
        return
    jobs = wf["jobs"]
    combine_ids = [k for k, j in jobs.items()
                   if any("tools/slumbot_combine.sh" in s.get("run", "") for s in j.get("steps", []))]
    assert len(combine_ids) == 1, f"jobs running tools/slumbot_combine.sh: {combine_ids}"
    j = jobs[combine_ids[0]]
    shard_ids = [k for k, v in jobs.items() if "shard" in (v.get("strategy") or {}).get("matrix", {})]
    assert shard_ids, "no job with a `shard` matrix"
    needs = j.get("needs")
    needs = [needs] if isinstance(needs, str) else (needs or [])
    assert set(shard_ids) <= set(needs), (shard_ids, needs)
    cond = str(j.get("if", "")).replace("${{", "").replace("}}", "").strip()
    assert cond == "always()", f"combine job `if` is {j.get('if')!r}"


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            print(name)
            fn()
    print("ok")
