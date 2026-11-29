#!/usr/bin/env python3
"""Mutation runner. Full runs are local only, never in CI; `--check-catalogue` is cheap and CI-safe.

Each mutant is applied in a throwaway detached worktree of HEAD (outside the
repo), rebuilt, and run against a named test set. A test kills a mutant when
it exits nonzero (a timeout counts as killed). Results are compared with the
catalogue's `expect` lists. The real working tree is never touched.

--jobs N (default 3) runs N mutants at once, each in its own worktree with its own build; the report
stays in catalogue order.

Catalogue: JSON list of {id, file, find, replace, what, expect, why_survives}.
`find` must match exactly once in its file, otherwise the entry is stale: a run refuses to start and
`--check-catalogue` prints it and exits 1.
`expect: []` marks a known survivor.

  PY=/path/to/python tools/mutants/run.py [--catalogue P] [--only A,B]
                                          [--tests T,U] [--out DIR]
Exit 1 if an expected test did not kill, a known survivor was killed, or a
entry is stale. Exit 2 if the repo state changed during the run.

Known limits (not fixed):
- Caught = nonzero exit. Timeouts and `make` compile errors count as caught for
  the expect check but are labelled "timeout" / "compile-error" in the matrix.
  Every selected test must first pass on the unmutated base, else exit 1.
- A timeout kills only the direct child, not its descendants.
- The before/after check is fatal only if a tracked file changed or one of
  this run's own worktrees is left over. Untracked files and other worktrees
  appearing or vanishing mid-run (other processes) are printed as notes.
"""
import argparse, concurrent.futures, json, os, re, shutil, subprocess, sys, tempfile, threading, time

ROOT = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip()
PY = os.environ.get("PY") or sys.exit("set PY to the python with pybind11, pokerkit, chipzen-bot")
SOLVER_SRC = ["chipzen/solver.cpp", "montecarlo/MonteCarloSimulator.cpp",
              "model/advanced_hand_evaluator.cpp", "model/card.cpp"]

# name -> (argv with {py} and {solver}, extra env, timeout seconds). Mirrors .github/workflows/ci.yml.
TESTS = {
    "solver": (["{py}", "chipzen/test_solver.py", "{solver}"], {}, 600),
    "sdk": (["{py}", "chipzen/test_bot_sdk.py"], {"PYTHONPATH": "chipzen"}, 600),
    "v4": (["{py}", "chipzen/test_v4.py"], {"PYTHONPATH": "chipzen", "POKERCPP_SIMS": "2000"}, 900),
    "logging": (["{py}", "chipzen/test_logging.py"], {}, 300),
    "engine_seed": (["{py}", "-m", "pytest"], {"PYTEST_ADDOPTS": "chipzen/test_engine_seed.py"}, 600),
    "replay": (["{py}", "chipzen/test_replay.py"], {"PYTHONPATH": "chipzen"}, 600),
    "preflop_realization": (["{py}", "chipzen/test_preflop_realization.py"], {}, 600),
    "suit_relabel": (["{py}", "chipzen/test_suit_relabel.py"], {}, 600),
    "import_logs": (["{py}", "tools/test_import_logs.py"], {}, 300),
    "slumbot_why": (["{py}", "tools/test_slumbot_why.py"], {}, 300),
    "range_lab": (["{py}", "-m", "pytest", "tools/test_range_lab.py", "-q"], {}, 600),
    "river_cf": (["{py}", "tools/test_river_cf.py"], {}, 600),
    "play_match": (["{py}", "tools/test_play_match.py"], {}, 300),
    "paired": (["{py}", "tools/test_paired.py"], {}, 600),
    "bench_coerced": (["{py}", "tools/test_bench_coerced.py"], {"PYTHONPATH": "chipzen"}, 600),
    "opponent": (["{py}", "chipzen/test_opponent.py"], {"PYTHONPATH": "chipzen"}, 600),
    "slumbot_exit": (["{py}", "tools/test_slumbot_exit.py"], {"PYTHONPATH": "chipzen"}, 300),
    "check_catalogue": (["{py}", "tools/test_check_catalogue.py"], {}, 300),
    "slumbot_ci": (["{py}", "tools/test_slumbot_ci.py"], {"https_proxy": "http://127.0.0.1:9"}, 300),
    "slumbot_report": (["{py}", "tools/test_slumbot_report.py"], {}, 300),
    "slumbot_combine": (["{py}", "tools/test_slumbot_combine.py"], {}, 300),
    "slumbot_luck": (["{py}", "tools/test_slumbot_luck.py"], {}, 600),
    "slumbot_luck_eval": (["{py}", "tools/test_slumbot_luck_eval.py"], {}, 300),
    "opponent_stats": (["{py}", "chipzen/test_opponent_stats.py"], {"PYTHONPATH": "chipzen"}, 900),
    "decide_constants": (["{py}", "chipzen/test_decide_constants.py"], {"PYTHONPATH": "chipzen"}, 600),
    "villain_raises": (["{py}", "chipzen/test_villain_raises.py"], {"PYTHONPATH": "chipzen"}, 600),
    "call_narrow": (["{py}", "chipzen/test_call_narrow.py"], {"PYTHONPATH": "chipzen"}, 600),
    "wire": (["{py}", "chipzen/test_wire.py"], {"PYTHONPATH": "chipzen"}, 600),
    "parity": (["{py}", "tools/test_parity.py", "--pairs", "50"], {"PYTHONPATH": "chipzen"}, 1200),
    "match": (["{py}", "tools/test_match.py"], {"PYTHONPATH": "chipzen"}, 600),
    "wire_default": (["{py}", "tools/test_wire_default.py"], {"PYTHONPATH": "chipzen"}, 600),
    "aa_seeded": (["{py}", "tools/test_aa_seeded.py"], {"PYTHONPATH": "chipzen"}, 600),
    "decide_properties": (["make", "test_decide_properties"], {}, 900),
    "eval_exhaustive": (["make", "test_eval_exhaustive"], {}, 900),
    "eval_order": (["make", "test_eval_order"], {}, 900),
}
MAKE_TESTS = {"decide_properties", "eval_exhaustive", "eval_order"}  # build and run themselves, no engine needed


def sh(argv, cwd, env=None, timeout=None):
    """Run, return (exit code or 'timeout', output tail)."""
    e = dict(os.environ, **(env or {}))
    try:
        p = subprocess.run(argv, cwd=cwd, env=e, text=True, capture_output=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr)[-4000:]
    except subprocess.TimeoutExpired:
        return "timeout", ""


BASE = "HEAD"


def snapshot():
    return [subprocess.check_output(c, cwd=ROOT, text=True)
            for c in (["git", "status", "--short"], ["git", "worktree", "list"])]


def stale(cat, base):
    """[(id, matches)] for entries whose find does not occur exactly once in its file as committed at base,
    the bytes every mutant is applied to."""
    bad = []
    for m in cat:
        r = subprocess.run(["git", "show", f"{base}:{m['file']}"], cwd=ROOT, capture_output=True, text=True)
        n = r.stdout.count(m["find"]) if m["find"] and r.returncode == 0 else 0
        if n != 1: bad.append((m["id"], n))
    return bad


GIT_LOCK = threading.Lock()  # git worktree add/remove touch the shared repo's metadata; one at a time


def run_mutant(m, tests, tmp, tails=None):
    """m=None runs the unmutated base. Returns (status, {test: 'killed'|'survived'|'timeout'|'compile-error'}, note).
    status: ok|BUILD-FAIL|BAD-ID|BAD-PATH. tails (optional dict) gets the output of each failing test."""
    mid = m["id"] if m else "baseline"
    if not re.fullmatch(r"[A-Za-z0-9_-]+", mid):
        return "BAD-ID", {}, "id must match [A-Za-z0-9_-]+"
    wt = os.path.join(tmp, "wt-" + mid)
    try:
        with GIT_LOCK:
            subprocess.run(["git", "worktree", "add", "--detach", wt, BASE], cwd=ROOT, check=True, capture_output=True)
        if m:
            path = os.path.realpath(os.path.join(wt, m["file"]))
            if not path.startswith(os.path.realpath(wt) + os.sep):
                return "BAD-PATH", {}, f"{m['file']} escapes the worktree"
            src = open(path).read()  # the upfront stale() check guarantees one match
            open(path, "w").write(src.replace(m["find"], m["replace"]))
        need_engine = any(t not in MAKE_TESTS for t in tests)
        solver = os.path.join(tmp, "solver-" + mid)
        steps = []
        if need_engine:
            steps.append((["tools/build_engine.sh"], {"PY": PY}))
        if "solver" in tests:
            steps.append((["g++", "-std=c++17", "-O2", "-o", solver] + SOLVER_SRC, {}))
        for argv, env in steps:
            rc, out = sh(argv, wt, env, 900)
            if rc != 0:
                return "BUILD-FAIL", {}, f"{' '.join(argv[:2])} -> {rc}: {out[-300:]}"
        res = {}
        for t in tests:
            argv, env, to = TESTS[t]
            argv = [a.format(py=PY, solver=solver) for a in argv]
            rc, out = sh(argv, wt, env, to)
            if rc == 0:
                res[t] = "survived"
            else:
                res[t] = "timeout" if rc == "timeout" else (
                    "compile-error" if t in MAKE_TESTS and "error:" in out else "killed")
                if tails is not None:
                    tails[t] = out
        return "ok", res, ""
    finally:
        with GIT_LOCK:
            subprocess.run(["git", "worktree", "remove", "--force", wt], cwd=ROOT, capture_output=True)
            subprocess.run(["git", "worktree", "prune"], cwd=ROOT, capture_output=True)


def main():
    ap = argparse.ArgumentParser(description="Full runs are local only, never in CI; --check-catalogue is CI-safe.")
    ap.add_argument("--catalogue", default=os.path.join(ROOT, "tools/mutants/catalogue.json"))
    ap.add_argument("--only")
    ap.add_argument("--tests")
    ap.add_argument("--out")
    ap.add_argument("--check-catalogue", action="store_true", help="only check every find matches once")
    ap.add_argument("--jobs", type=int, default=3, help="mutants run at once (the baseline runs alone first)")
    a = ap.parse_args()
    if a.jobs < 1:
        ap.error("--jobs must be at least 1")

    global BASE
    BASE = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    bad = stale(json.load(open(a.catalogue)), BASE)
    for id_, n in bad:
        print(f"STALE {id_}: find matched {n} times", file=sys.stderr)
    if bad or a.check_catalogue:
        sys.exit(1 if bad else 0)
    print("Full runs are local only, never in CI.")
    print("base commit", BASE)
    if subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, text=True):
        sys.exit("tracked files are dirty; commit or stash first")
    cat = json.load(open(a.catalogue))
    if a.only:
        ids = a.only.split(",")
        cat = [m for m in cat if m["id"] in ids]
        missing = set(ids) - {m["id"] for m in cat}
        if missing:
            sys.exit(f"unknown mutant ids: {sorted(missing)}")
    tests = list(TESTS) if a.tests is None else [t for t in a.tests.split(",") if t]
    bad = [t for t in tests if t not in TESTS]
    if bad:
        sys.exit(f"unknown tests: {bad}")

    out = a.out or tempfile.mkdtemp(prefix="mutants-out-")
    os.makedirs(out, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="mutants-wt-")
    before, t0, rows, fails = snapshot(), time.time(), [], []
    try:
        tails = {}
        status, res, note = run_mutant(None, tests, tmp, tails)
        if status != "ok":
            sys.exit(f"baseline failed: {status}: {note}")
        for t, r in res.items():
            if r != "survived":
                sys.exit(f"baseline failed: {t} ({r}): " + "\n".join(tails[t].strip().splitlines()[-8:]))
        print("baseline: all selected tests pass on", BASE[:7])
        pool = concurrent.futures.ThreadPoolExecutor(a.jobs)
        try:
            futs = [pool.submit(run_mutant, m, tests, tmp) for m in cat]
            for m, fut in zip(cat, futs):  # report in catalogue order as each result is ready
                status, res, note = fut.result()
                killed = {t for t, r in res.items() if r != "survived"}
                expect = set(m.get("expect", []))
                problems = []
                if status != "ok":
                    problems.append(f"{status}: {note}")
                else:
                    missed = sorted(expect - killed)  # a test not run counts as missed
                    if missed:
                        problems.append(f"expected kill missed: {missed}")
                    if not expect and killed:
                        problems.append(f"known survivor was killed by {sorted(killed)}")
                extra = sorted(killed - expect) if expect else []
                fails += [f"{m['id']}: {p}" for p in problems]
                rows.append({"id": m["id"], "file": m["file"], "what": m.get("what", ""), "status": status,
                             "results": res, "expect": sorted(expect), "extra_kills": extra, "problems": problems})
                print(f"{m['id']}: {status} killed={sorted(killed)} {'FAIL' if problems else 'ok'}", flush=True)
        finally:
            pool.shutdown(cancel_futures=True)  # on an abort, only the running mutants finish, not the queue
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        subprocess.run(["git", "worktree", "prune"], cwd=ROOT, capture_output=True)
    wall = time.time() - t0

    md = [f"# Mutation matrix (wall {wall:.0f}s, base {BASE[:7]})", "", "| mutant | status | " + " | ".join(tests) + " | extra kills |",
          "|---|---|" + "---|" * (len(tests) + 1)]
    for r in rows:
        md.append(f"| {r['id']} | {r['status']} | " + " | ".join(r["results"].get(t, "-") for t in tests)
                  + f" | {','.join(r['extra_kills'])} |")
    if fails:
        md += ["", "Failures:"] + [f"- {f}" for f in fails]
    open(os.path.join(out, "matrix.md"), "w").write("\n".join(md) + "\n")
    json.dump({"wall_seconds": wall, "tests": tests, "mutants": rows, "failures": fails},
              open(os.path.join(out, "matrix.json"), "w"), indent=1)
    print("\n".join(md))
    print(f"matrix written to {out}")

    after = snapshot()
    import difflib
    ours = os.path.basename(tmp) in after[1]  # this run's own worktrees only, not another run's
    tracked = lambda t: [l for l in t.splitlines() if not l.startswith("??")]
    if tracked(after[0]) != tracked(before[0]) or ours:
        print("FATAL: tracked files or our worktrees changed during the run", file=sys.stderr)
        sys.exit(2)
    for name, i in (("status", 0), ("worktree list", 1)):
        d = [l for l in difflib.unified_diff(before[i].splitlines(), after[i].splitlines(), lineterm="", n=0)
             if l[0] in "+-" and l[:3] not in ("+++", "---")]
        if d:
            print(f"note: {name} changed by another process during the run (tolerated):", *d, sep="\n  ")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
