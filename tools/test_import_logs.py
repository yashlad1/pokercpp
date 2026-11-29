#!/usr/bin/env python3
"""Black-box tests for tools/import_logs.py (--interrupted, --out)."""
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time

TOOL = pathlib.Path(__file__).resolve().parent / "import_logs.py"
HOME = str(pathlib.Path.home())
UUID = "123e4567-e89b-12d3-a456-426614174000"
BODY = f"2026-11-26 12:34:56 token cz_extbot_AbC123xyz id {UUID} path {HOME}/chipzen-run/x\n"
ENDED = BODY + "2026-11-26 12:40:00 session ended\n"
EXPECT_NAME = "2026-11-26_123456-{}.log"

SUB = "run-" + "external"  # built by concatenation: the real guard matches this text


# Every tool run sees a stub pgrep first on PATH, never the real process list,
# so parallel copies of this suite can't see each other's sessions.
_STUB = tempfile.mkdtemp(prefix="stub-pgrep-")
ARGS_FILE = pathlib.Path(_STUB) / "args"
STUB_PGREP = pathlib.Path(_STUB) / "pgrep"


def stub_pgrep(code):
    STUB_PGREP.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > "{ARGS_FILE}"\nexit {code}\n')
    STUB_PGREP.chmod(0o755)


stub_pgrep(1)  # default: no live session


def tool(out, *args):
    r = subprocess.run([sys.executable, str(TOOL), "--out", str(out), *args],
                       capture_output=True, text=True,
                       env=dict(os.environ, PATH=f"{_STUB}:{os.environ['PATH']}"))
    return r.returncode, r.stdout + r.stderr


def written(out):
    return sorted(p.name for p in pathlib.Path(out).glob("*")) if pathlib.Path(out).exists() else []


def setup(d, **logs):
    d = pathlib.Path(d)
    paths = []
    for name, text in logs.items():
        p = d / f"{name}.log"
        p.write_text(text)
        paths.append(str(p))
    return d / "out", paths


def test_skip_without_flag():
    with tempfile.TemporaryDirectory() as d:
        out, (log,) = setup(d, a=BODY)
        rc, txt = tool(out, log)
        assert rc == 0, txt
        assert "skip, session not ended yet: a.log" in txt, txt
        assert written(out) == []


def test_import_interrupted():
    with tempfile.TemporaryDirectory() as d:
        out, (log,) = setup(d, a=BODY)
        rc, txt = tool(out, "--interrupted", log)
        assert rc == 0, txt
        assert written(out) == [EXPECT_NAME.format("a")], written(out)
        got = (out / EXPECT_NAME.format("a")).read_text()
        assert "cz_extbot_[REDACTED]" in got and "AbC123xyz" not in got
        assert "[uuid]" in got and UUID not in got
        assert HOME not in got and "~/chipzen-run/x" in got


def test_completed_without_flag():
    with tempfile.TemporaryDirectory() as d:
        out, (log,) = setup(d, a=ENDED)
        rc, txt = tool(out, log)
        assert rc == 0, txt
        assert written(out) == [EXPECT_NAME.format("a")]


def test_reimport():
    with tempfile.TemporaryDirectory() as d:
        out, (log,) = setup(d, a=ENDED)
        tool(out, log)
        rc, txt = tool(out, log)
        assert rc == 0, txt
        assert "already imported: " + EXPECT_NAME.format("a") in txt, txt


def test_mix_refused_whole_call():
    stub_pgrep(0)
    with tempfile.TemporaryDirectory() as d:
        out, paths = setup(d, done=ENDED, cut=BODY)
        rc, txt = tool(out, "--interrupted", *paths)
        stub_pgrep(1)
        assert rc != 0, txt
        assert "refusing:" in txt, txt
        assert written(out) == []

STAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{6}-a\.log$")
TS_LINES = "2026-11-26 21:50:25 hello\n2026-11-26 21:55:00 session ended\n"


def inside_out(out):
    return [p for p in pathlib.Path(out).iterdir() if p.is_file()] and \
        [p for p in pathlib.Path(out).rglob("*")] == list(pathlib.Path(out).iterdir())


def test_warning_first_line():
    with tempfile.TemporaryDirectory() as d:
        out, (log,) = setup(d, a="Warning: something /some/path\n" + TS_LINES)
        rc, txt = tool(out, log)
        assert rc == 0, txt
        assert written(out) == ["2026-11-26_215025-a.log"], written(out)
        assert inside_out(out)


def test_path_in_first_line():
    with tempfile.TemporaryDirectory() as d:
        out, (log,) = setup(d, a="/tmp/x/y: No such file\n" + TS_LINES)
        rc, txt = tool(out, log)
        assert rc == 0, txt
        names = written(out)
        assert len(names) == 1 and STAMP_RE.match(names[0]), names
        assert inside_out(out)


def test_no_timestamp_uses_mtime():
    with tempfile.TemporaryDirectory() as d:
        out, (log,) = setup(d, a="no stamp here\nsession ended\n")
        t = 1700000000
        os.utime(log, (t, t))
        rc, txt = tool(out, log)
        assert rc == 0, txt
        want = time.strftime("%Y-%m-%d_%H%M%S", time.localtime(t)) + "-a.log"
        assert written(out) == [want], (written(out), want)
        assert inside_out(out)


def test_normal_log_name_unchanged():
    with tempfile.TemporaryDirectory() as d:
        out, (log,) = setup(d, a=TS_LINES)
        rc, txt = tool(out, log)
        assert rc == 0, txt
        assert written(out) == ["2026-11-26_215025-a.log"], written(out)


def test_live_session_blocks_and_pattern():
    stub_pgrep(0)
    try:
        with tempfile.TemporaryDirectory() as d:
            out, (log,) = setup(d, a=BODY)
            rc, txt = tool(out, "--interrupted", log)
    finally:
        stub_pgrep(1)
    assert rc != 0, txt
    assert any(l.startswith("refusing:") for l in txt.splitlines()), txt
    assert written(out) == []
    assert ARGS_FILE.read_text().split("\n")[:-1] == ["-f", "chipzen-sdk " + SUB], ARGS_FILE.read_text()


def test_pgrep_error_fails_closed():
    stub_pgrep(2)
    try:
        with tempfile.TemporaryDirectory() as d:
            out, (log,) = setup(d, a=BODY)
            rc, txt = tool(out, "--interrupted", log)
    finally:
        stub_pgrep(1)
    assert rc != 0, txt
    assert written(out) == []


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            print(name)
            fn()
    print("ok")
