import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]


def test_pinned_plan_requires_one_known_package():
    plan = ROOT / "scoreboard/npm/plan.py"
    for only in ("", "jose,jws", "no-such-package"):
        result = subprocess.run([sys.executable, str(plan)], env=dict(os.environ, ONLY=only, REVISION="a" * 40), capture_output=True)
        assert result.returncode != 0
    result = subprocess.check_output([sys.executable, str(plan)], env=dict(os.environ, ONLY="jose", REVISION="a" * 40))
    assert json.loads(result) == [{"name": "jose", "slug": "jose", "revision": "a" * 40}]


def test_trace_uses_requested_commit(tmp_path):
    if not shutil.which("node"):
        pytest.skip("the npm trace fixture requires Node")
    upstream = tmp_path / "upstream"
    upstream.mkdir()

    def git(*args):
        return subprocess.check_output(["git", "-C", str(upstream), *args], text=True).strip()

    git("init", "-q")
    (upstream / "package.json").write_text(json.dumps({"name": "fixture", "version": "1.0.0"}))
    for revision in ("first", "second"):
        tests = ["first"] if revision == "first" else ["first", "second"]
        (upstream / "fixture.js").write_text(
            "const test = require('node:test');\n" + "\n".join(f"test('{name}', () => {{}});" for name in tests)
        )
        git("add", ".")
        git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", revision)
        if revision == "first":
            pinned = git("rev-parse", "HEAD")

    # Only the Git transport is redirected. The scoreboard runs its normal trace.
    runner = tmp_path / "scoreboard/npm"
    runner.mkdir(parents=True)
    shutil.copyfile(ROOT / "scoreboard/npm/run_one.py", runner / "run_one.py")
    shutil.copyfile(ROOT / "scoreboard/provenance.py", runner.parent / "provenance.py")
    (runner / "packages.json").write_text(json.dumps([{"name": "fixture", "repo": "sample/fixture",
        "install": [["node", "--version"]], "test": ["node", "--test", "--test-reporter=tap", "fixture.js"]}]))
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), GIT_CONFIG_COUNT="1",
               GIT_CONFIG_KEY_0=f"url.{upstream.as_uri()}.insteadOf",
               GIT_CONFIG_VALUE_0="https://github.com/sample/fixture.git")

    for revision, expected in [(pinned, "1 passed"), ("", "2 passed"), ("0" * 40, None)]:
        subprocess.run([sys.executable, str(runner / "run_one.py"), "fixture"],
                       env=dict(env, REVISION=revision), check=True)
        record = json.loads((runner / "results/fixture.json").read_text())
        if expected is None:
            assert record["status"] == "could not check out revision" and "test_summary" not in record
        else:
            assert record["test_summary"] == expected
            assert record["commit_sha"] == (revision or git("rev-parse", "HEAD"))
