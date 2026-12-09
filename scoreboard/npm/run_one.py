"""Trace one npm package's own test suite and write scoreboard/npm/results/<name>.json.

    python scoreboard/npm/run_one.py <name>

Runs on a clean machine: clones the project, installs it with the package
manager it uses, then runs its tests under the quantum-anything probe. Nothing
is assumed to work: every step that fails is recorded as it is.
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
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "src"))
sys.path.insert(0, str(HERE.parent))

from provenance import run_provenance  # noqa: E402
from quantum_anything import algorithms  # noqa: E402
from quantum_anything.trace import probe_env, read_events  # noqa: E402

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
MANAGERS = ("pnpm", "yarn", "bun", "npm")


def run(cmd, cwd=None, env=None, timeout=1500):
    found = shutil.which(cmd[0])
    try:
        done = subprocess.run([found or cmd[0], *cmd[1:]], cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
        return done.returncode, ANSI.sub("", done.stdout + done.stderr)
    except subprocess.TimeoutExpired as error:
        out = error.stdout or b""
        return 124, f"timed out after {timeout}s\n" + ANSI.sub("", out.decode(errors="replace") if isinstance(out, bytes) else out)
    except FileNotFoundError as error:
        return 127, str(error)


def manager_of(src: Path) -> str:
    try:
        declared = str(json.loads((src / "package.json").read_text(encoding="utf-8")).get("packageManager") or "").split("@")[0]
    except (OSError, ValueError):
        declared = ""
    if declared in MANAGERS:
        return declared
    for name, locks in (("pnpm", ("pnpm-lock.yaml",)), ("yarn", ("yarn.lock",)), ("bun", ("bun.lock", "bun.lockb"))):
        if any((src / lock).is_file() for lock in locks):
            return name
    return "npm"


def install_commands(manager: str, src: Path) -> list:
    if manager == "pnpm":
        return [["pnpm", "install", "--frozen-lockfile"], ["pnpm", "install"]]
    if manager == "yarn":
        return [["yarn", "install"]]
    if manager == "bun":
        return [["bun", "install"]]
    locked = (src / "package-lock.json").is_file() or (src / "npm-shrinkwrap.json").is_file()
    return ([["npm", "ci"]] if locked else []) + [["npm", "install"]]


def _last(pattern: str, log: str):
    found = re.findall(pattern, log, re.M)
    return found[-1] if found else None


def test_summary(log: str) -> str:
    """What the test runner said, written like pytest writes it: `12 passed, 1 failed`."""
    jest = _last(r"^\s*Tests:?\s+(\d[^\n]*)$", log)  # Jest and Vitest
    if jest and re.search(r"\d+ (passed|failed)", jest):
        summary = re.sub(r"\s*\|\s*", ", ", re.sub(r"\s+", " ", jest)).strip()
        broken = _last(r"^\s*Test (?:Suites|Files):?\s+(\d+) failed", log)  # files that did not even load
        return summary + (f", {broken} test files failed" if broken else "")
    passed = _last(r"^\s*(\d+) passing\b", log)  # Mocha
    if passed is not None:
        failed = _last(r"^\s*(\d+) failing\b", log)
        return f"{passed} passed" + (f", {failed} failed" if failed else "")
    passed = _last(r"^(?:#|ℹ)\s*pass\s+(\d+)", log)  # node:test, tap, tape
    if passed is not None:
        failed = _last(r"^(?:#|ℹ)\s*fail\s+(\d+)", log)
        return f"{passed} passed" + (f", {failed} failed" if failed and failed != "0" else "")
    passed = _last(r"^\s*(\d+) tests? passed\b", log)  # AVA
    if passed is not None:
        failed = _last(r"^\s*(\d+) tests? failed\b", log)
        return f"{passed} passed" + (f", {failed} failed" if failed else "")
    specs = _last(r"^(\d+) specs?, (\d+) failures?", log)  # Jasmine
    if specs:
        return f"{int(specs[0]) - int(specs[1])} passed" + (f", {specs[1]} failed" if specs[1] != "0" else "")
    passed = len(re.findall(r"^ok \d+", log, re.M))  # plain TAP with no totals
    if passed:
        failed = len(re.findall(r"^not ok \d+", log, re.M))
        return f"{passed} passed" + (f", {failed} failed" if failed else "")
    return ""


def main() -> int:
    name = sys.argv[1]
    packages = {entry["name"]: entry for entry in json.loads((HERE / "packages.json").read_text(encoding="utf-8"))}
    entry = packages[name]
    revision = os.environ.get("REVISION", "").strip().lower()
    if revision and not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise SystemExit("REVISION must be a full 40-character commit SHA")
    out_dir = HERE / "results"
    out_dir.mkdir(exist_ok=True)
    _, node = run(["node", "--version"])
    result = {"name": name, "repo": entry["repo"], "rank": entry.get("rank"), "status": "", "steps": [], "node": node.strip()}

    def finish(status: str) -> int:
        result["status"] = status
        result.update(run_provenance())
        (out_dir / f"{name.replace('/', '__')}.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({k: v for k, v in result.items() if k not in ("steps", "operations")}, indent=1))
        return 0

    work = Path(tempfile.mkdtemp(prefix="board-"))
    src = work / "src"
    extra = ["--recurse-submodules", "--shallow-submodules"] if entry.get("submodules") else []
    clone_options = ["--no-checkout"] if revision else extra
    code, log = run(["git", "clone", "--depth", "1", *clone_options, f"https://github.com/{entry['repo']}.git", str(src)], timeout=600)
    if code != 0:
        result["steps"].append({"step": "clone", "exit": code, "tail": log[-400:]})
        return finish("could not clone")
    if revision:
        result["requested_commit"] = revision
        commands = [["git", "fetch", "--depth", "1", "origin", revision],
                    ["git", "checkout", "--detach", revision]]
        if entry.get("submodules"):
            commands.append(["git", "submodule", "update", "--init", "--recursive", "--depth", "1"])
        for command in commands:
            code, log = run(command, cwd=src, timeout=600)
            if code:
                result["steps"].append({"step": " ".join(command), "exit": code, "tail": log[-400:]})
                return finish("could not check out revision")
    code, commit = run(["git", "log", "-1", "--format=%H %h %cs"], cwd=src)
    if code:
        return finish("could not read revision")
    result["commit_sha"], result["commit"], result["commit_date"] = commit.split()
    if revision and result["commit_sha"] != revision:
        return finish("could not check out revision")
    project = src / entry["subdir"] if entry.get("subdir") else src

    quiet = dict(os.environ, CI="1", NO_COLOR="1", FORCE_COLOR="0", npm_config_fund="false", npm_config_audit="false")
    manager = entry.get("manager") or manager_of(src)
    result["manager"] = manager
    installed = False
    # A package inside a large repository can be installed on its own when the repository does not need to be.
    install_dir = project if entry.get("install_in_subdir") else src
    if entry.get("install_in_subdir") and not entry.get("manager"):
        manager = result["manager"] = manager_of(project)
    for command in entry.get("install") or install_commands(manager, install_dir):
        code, log = run(command, cwd=install_dir, env=quiet, timeout=1500)
        result["steps"].append({"step": " ".join(command), "exit": code, "tail": log[-300:] if code else ""})
        if code == 0:
            installed = True
            break
    if not installed:
        return finish("could not install")
    for where, commands in ((src, entry.get("build_root", [])), (project, entry.get("build", []))):
        for command in commands:
            code, log = run(command, cwd=where, env=quiet, timeout=1500)
            result["steps"].append({"step": " ".join(command), "exit": code, "tail": log[-300:] if code else ""})

    trace_dir = work / "trace"
    trace_dir.mkdir()
    command = entry.get("test") or [manager, "test"]
    env = probe_env(dict(quiet), trace_dir, project)
    env.update(entry.get("env", {}))
    started = time.monotonic()
    code, log = run(command, cwd=project, env=env, timeout=int(entry.get("timeout", 1500)))
    result["seconds"] = round(time.monotonic() - started, 1)
    result["test_exit"] = code
    result["test_command"] = " ".join(command)
    result["test_summary"] = test_summary(log)
    result["steps"].append({"step": result["test_command"], "exit": code, "tail": log[-600:]})

    events = read_events(trace_dir)
    operations: dict = {}
    for event in events:
        slot = operations.setdefault((event.alg, event.op), {"algorithm": event.alg, "family": algorithms.family(event.alg), "operation": event.op, "calls": 0, "sites": set()})
        slot["calls"] += event.n
        slot["sites"].add(event.where)
    result["operations"] = sorted(({**slot, "sites": len(slot["sites"])} for slot in operations.values()), key=lambda s: (s["family"], s["algorithm"], s["operation"]))
    keys = [event for event in events if event.op != "tls-handshake"]
    result["public_key_calls"] = sum(event.n for event in keys)
    result["call_sites"] = len({event.where for event in keys})
    families: dict = {}
    for event in keys:
        fam = algorithms.family(event.alg)
        families[fam] = families.get(fam, 0) + event.n
    result["calls_by_family"] = families
    result["post_quantum_algorithms"] = sorted({e.alg for e in keys if algorithms.post_quantum(e.alg)})
    tls: dict = {}
    for event in events:
        if event.op == "tls-handshake":
            tls[event.alg] = tls.get(event.alg, 0) + event.n
    result["tls_handshakes"] = dict(sorted(tls.items()))
    shutil.rmtree(work, ignore_errors=True)

    if code == 124:
        return finish("timed out, partial")
    if not result["test_summary"]:
        return finish("tests did not run")
    return finish("traced")


if __name__ == "__main__":
    raise SystemExit(main())
