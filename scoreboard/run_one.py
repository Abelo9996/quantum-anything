"""Trace one package's own test suite and write scoreboard/results/<name>.json.

    python scoreboard/run_one.py <name>

Runs on a clean machine: clones the project, builds a virtual environment for
it, installs it with its test dependencies as well as that can be guessed,
then runs its tests under the quantum-anything probe. Nothing is assumed to
work: every step that fails is recorded as it is.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from provenance import run_provenance  # noqa: E402
from quantum_anything import algorithms  # noqa: E402
from quantum_anything.trace import probe_env, read_events  # noqa: E402

WANTED_EXTRAS = ("test", "tests", "testing", "dev", "develop", "crypto")
REQUIREMENT_FILES = (
    "requirements-test.txt", "requirements-tests.txt", "test-requirements.txt", "requirements-dev.txt",
    "dev-requirements.txt", "requirements_test.txt", "requirements_dev.txt", "requirements/test.txt",
    "requirements/tests.txt", "requirements/dev.txt", "tests/requirements.txt", "test/requirements.txt",
)
SUMMARY = re.compile(r"(\d+ (?:passed|failed|error|errors|skipped|xfailed|xpassed|deselected|warnings?)\b.*) in [\d.]+s")


def run(cmd, cwd=None, env=None, timeout=1200):
    try:
        done = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, errors="replace")
        return done.returncode, (done.stdout + done.stderr)
    except subprocess.TimeoutExpired as error:
        return 124, f"timed out after {timeout}s\n{error.stdout or ''}"
    except FileNotFoundError as error:
        return 127, str(error)


def find_extras(src: Path) -> list[str]:
    found: list[str] = []
    pyproject = src / "pyproject.toml"
    if pyproject.is_file():
        try:
            data = tomllib.loads(pyproject.read_text())
            found += list((data.get("project", {}).get("optional-dependencies") or {}).keys())
            found += list((data.get("tool", {}).get("poetry", {}).get("extras") or {}).keys())
        except (tomllib.TOMLDecodeError, OSError):
            pass
    for name in ("setup.cfg", "setup.py"):
        path = src / name
        if path.is_file():
            text = path.read_text(errors="replace")
            found += [extra for extra in WANTED_EXTRAS if re.search(rf"^\s*['\"]?{extra}['\"]?\s*[=:]", text, re.M)]
    return [extra for extra in WANTED_EXTRAS if extra in set(found)]


def find_groups(src: Path) -> list[str]:
    pyproject = src / "pyproject.toml"
    if not pyproject.is_file():
        return []
    try:
        groups = tomllib.loads(pyproject.read_text()).get("dependency-groups") or {}
    except (tomllib.TOMLDecodeError, OSError):
        return []
    return [name for name in ("test", "tests", "testing", "dev") if name in groups]


def main() -> int:
    name = sys.argv[1]
    packages = {entry["name"]: entry for entry in json.loads((HERE / "packages.json").read_text())}
    entry = packages[name]
    out_dir = HERE / "results"
    out_dir.mkdir(exist_ok=True)
    result = {
        "name": name,
        "repo": entry["repo"],
        "rank": entry.get("rank"),
        "status": "",
        "steps": [],
        "python": sys.version.split()[0],
    }

    def finish(status: str) -> int:
        result["status"] = status
        result.update(run_provenance())
        (out_dir / f"{name}.json").write_text(json.dumps(result, indent=1) + "\n")
        print(json.dumps({k: v for k, v in result.items() if k not in ("steps", "operations")}, indent=1))
        return 0

    work = Path(tempfile.mkdtemp(prefix=f"board-{name}-"))
    src = work / "src"
    code, log = run(["git", "clone", "--depth", "1", f"https://github.com/{entry['repo']}.git", str(src)], timeout=600)
    if code != 0:
        result["steps"].append({"step": "clone", "exit": code, "tail": log[-400:]})
        return finish("could not clone")
    _, commit = run(["git", "log", "-1", "--format=%h %cs"], cwd=src)
    result["commit"], _, result["commit_date"] = commit.strip().partition(" ")
    project = src / entry["subdir"] if entry.get("subdir") else src

    env_dir = work / "env"
    code, log = run([sys.executable, "-m", "venv", str(env_dir)])
    python = str(env_dir / ("Scripts" if os.name == "nt" else "bin") / "python")
    pip = [python, "-m", "pip", "install", "-q", "--disable-pip-version-check"]
    run(pip + ["--upgrade", "pip"])
    run(pip + ["pytest"])

    extras = entry.get("extras", find_extras(project))
    installed = False
    for attempt in ([f".[{','.join(extras)}]"] if extras else []) + ["."]:
        code, log = run(pip + ["-e", attempt], cwd=project, timeout=1500)
        result["steps"].append({"step": f"pip install -e {attempt}", "exit": code, "tail": log[-300:] if code else ""})
        if code == 0:
            installed = True
            break
    if not installed:
        return finish("could not install")
    for group in find_groups(project):
        code, log = run(pip + ["--group", group], cwd=project, timeout=900)
        result["steps"].append({"step": f"pip install --group {group}", "exit": code})
    for req in REQUIREMENT_FILES:
        if (project / req).is_file():
            code, log = run(pip + ["-r", req], cwd=project, timeout=900)
            result["steps"].append({"step": f"pip install -r {req}", "exit": code})
    if entry.get("install"):
        code, log = run(pip + list(entry["install"]), cwd=project, timeout=900)
        result["steps"].append({"step": "pip install " + " ".join(entry["install"]), "exit": code, "tail": log[-300:] if code else ""})

    _, version = run([python, "-c", "import cryptography; print(cryptography.__version__)"])
    result["cryptography"] = version.strip().splitlines()[-1] if version.strip() else "not importable"

    trace_dir = work / "trace"
    trace_dir.mkdir()
    command = [python, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-o", "addopts=", *entry.get("tests", [])]
    env = probe_env(dict(os.environ), trace_dir, project)
    env.update(entry.get("env", {}))
    started = time.monotonic()
    code, log = run(command, cwd=project, env=env, timeout=int(entry.get("timeout", 1500)))
    result["seconds"] = round(time.monotonic() - started, 1)
    result["test_exit"] = code
    result["test_command"] = "pytest " + " ".join(entry.get("tests", []))
    summaries = SUMMARY.findall(log)
    result["test_summary"] = summaries[-1] if summaries else ""
    if not summaries:
        result["steps"].append({"step": "pytest", "exit": code, "tail": log[-600:]})

    events = read_events(trace_dir)
    operations: dict = {}
    for event in events:
        key = (event.alg, event.op)
        slot = operations.setdefault(key, {"algorithm": event.alg, "family": algorithms.family(event.alg), "operation": event.op, "calls": 0, "sites": set()})
        slot["calls"] += event.n
        slot["sites"].add(event.where)
    result["operations"] = sorted(
        ({**slot, "sites": len(slot["sites"])} for slot in operations.values()), key=lambda s: (s["family"], s["algorithm"], s["operation"])
    )
    result["public_key_calls"] = sum(event.n for event in events)
    result["call_sites"] = len({event.where for event in events})
    families: dict = {}
    for event in events:
        fam = algorithms.family(event.alg)
        families[fam] = families.get(fam, 0) + event.n
    result["calls_by_family"] = families
    result["post_quantum_algorithms"] = sorted({e.alg for e in events if algorithms.post_quantum(e.alg)})
    shutil.rmtree(work, ignore_errors=True)

    if code == 124:
        return finish("timed out, partial")
    if not summaries:
        return finish("tests did not run")
    return finish("traced")


if __name__ == "__main__":
    raise SystemExit(main())
