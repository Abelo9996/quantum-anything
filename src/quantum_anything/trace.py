"""Run a command with the runtime probes attached and collect what they saw."""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

PROBE_DIR = Path(__file__).parent / "_probe"


@dataclass(frozen=True)
class Event:
    op: str
    alg: str
    lib: str
    runtime: str
    site: str | None
    func: str | None
    app: str | None
    app_func: str | None
    chain: tuple[tuple[str, str], ...] = ()
    n: int = 1

    @property
    def where(self) -> str:
        """The line to show a person: their own code if we found it, else the library's."""
        return self.app or self.site or "(unknown)"

    @property
    def where_func(self) -> str:
        return (self.app_func if self.app else self.func) or ""

    @property
    def path_key(self) -> tuple[str, ...]:
        """Identity of the code path that reached this call."""
        return tuple(frame[0] for frame in self.chain) or (self.where,)

    @property
    def origin(self) -> str:
        """The outermost app frame, written like a pytest id: path::function."""
        if len(self.chain) < 2:
            return ""
        where, func = self.chain[-1]
        return f"{where.rsplit(':', 1)[0]}::{func}"

    def frames(self) -> list[str]:
        """Every app frame in both spellings, for matching allow rules."""
        out = []
        for where, func in self.chain:
            out.append(where)
            out.append(f"{where.rsplit(':', 1)[0]}::{func}")
        return out


@dataclass
class Run:
    command: list[str]
    exit_code: int
    seconds: float
    events: list[Event] = field(default_factory=list)
    log: Path | None = None

    @property
    def algorithms(self) -> set[str]:
        return {event.alg for event in self.events}


def probe_env(base: dict[str, str], trace_dir: Path, root: Path) -> dict[str, str]:
    env = dict(base)
    env["QUANTUM_ANYTHING_TRACE_DIR"] = str(trace_dir)
    env["QUANTUM_ANYTHING_ROOT"] = str(root)
    python_probe = str(PROBE_DIR / "py")
    env["PYTHONPATH"] = python_probe + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    node_probe = PROBE_DIR / "node" / "probe.cjs"
    if node_probe.is_file():
        flag = "--require " + json.dumps(str(node_probe))
        # First, so the probe is in place before any --require the project sets itself.
        env["NODE_OPTIONS"] = (flag + " " + env.get("NODE_OPTIONS", "")).strip()
        _shim_node(env, trace_dir, node_probe)
    return env


def _shim_node(env: dict[str, str], trace_dir: Path, node_probe: Path) -> None:
    """Put a `node` in front of the real one that loads the probe by itself.

    Many test scripts set NODE_OPTIONS themselves (`NODE_OPTIONS=--experimental-vm-modules jest`
    is a common one) and that throws away the probe that was passed in through it.
    A script that starts `node` by name still reaches this one.
    """
    if os.name == "nt":
        return  # a .cmd in front of node.exe would change how arguments are quoted
    real = shutil.which("node", path=env.get("PATH"))
    if not real:
        return
    shim_dir = trace_dir / "bin"
    try:
        shim_dir.mkdir(parents=True, exist_ok=True)
        shim = shim_dir / "node"
        shim.write_text(f"#!/bin/sh\nexec {shlex.quote(os.path.realpath(real))} --require {shlex.quote(str(node_probe))} \"$@\"\n", encoding="utf-8")
        shim.chmod(0o755)
    except OSError:
        return
    env["PATH"] = str(shim_dir) + os.pathsep + env.get("PATH", "")


def read_events(trace_dir: Path) -> list[Event]:
    """Merge the per-process trace files into one list with call counts."""
    firsts: dict[tuple, dict] = {}
    counts: dict[tuple, int] = {}
    for path in sorted(trace_dir.glob("*.jsonl")):
        seen_in_file: dict[tuple, int] = {}
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            chain = tuple((str(f[0]), str(f[1])) for f in (row.get("chain") or []) if len(f) == 2)
            row["chain"] = chain
            key = (row.get("runtime"), row.get("op"), row.get("alg"), row.get("lib"), row.get("site"), row.get("app"), chain)
            firsts.setdefault(key, row)
            if row.get("t") == "count":
                seen_in_file[key] = int(row.get("n") or 1)
            else:
                seen_in_file.setdefault(key, 1)
        for key, n in seen_in_file.items():
            counts[key] = counts.get(key, 0) + n
    events = []
    for key, row in firsts.items():
        events.append(
            Event(
                op=row.get("op") or "?",
                alg=row.get("alg") or "?",
                lib=row.get("lib") or "?",
                runtime=row.get("runtime") or "?",
                site=row.get("site"),
                func=row.get("func"),
                app=row.get("app"),
                app_func=row.get("app_func"),
                chain=row.get("chain") or (),
                n=counts.get(key, 1),
            )
        )
    events.sort(key=lambda e: (e.where, e.op, e.alg))
    return events


_ERROR_LINE = re.compile(r"\w*(Error|Exception)\b|\berror\s*:|command not found|No such file or directory|^E\s{2,}\S")


def first_error_line(log: Path | None, limit: int = 200) -> str:
    """The first line of a run's output that reads like an error, to say why the command failed."""
    if log is None:
        return ""
    try:
        text = Path(log).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    for line in text.splitlines():
        if _ERROR_LINE.search(line):
            line = " ".join(line.split())
            return line if len(line) <= limit else line[: limit - 3] + "..."
    return ""


def _launchable(command: list[str]) -> list[str]:
    """On Windows, npm, npx, yarn and pnpm are .cmd files, which are only found when the full name is given."""
    if os.name == "nt" and command:
        found = shutil.which(command[0])
        if found:
            return [found, *command[1:]]
    return command


def run_traced(
    command: list[str],
    root: Path,
    out_dir: Path,
    extra_env: dict[str, str] | None = None,
    show_output: bool = False,
) -> Run:
    out_dir.mkdir(parents=True, exist_ok=True)
    trace_dir = out_dir / "trace"
    trace_dir.mkdir(exist_ok=True)
    for stale in trace_dir.glob("*.jsonl"):
        stale.unlink()
    env = dict(os.environ)
    env.update(extra_env or {})
    env = probe_env(env, trace_dir, root)
    log_path = out_dir / "output.log"
    started = time.monotonic()
    with open(log_path, "wb") as log:
        try:
            process = subprocess.Popen(_launchable(command), cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        except FileNotFoundError:
            log.write(f"quantum-anything: command not found: {command[0]}\n".encode())
            return Run(command=command, exit_code=127, seconds=0.0, log=log_path)
        except OSError as error:  # not executable, for example
            log.write(f"quantum-anything: cannot run {command[0]}: {error}\n".encode())
            return Run(command=command, exit_code=126, seconds=0.0, log=log_path)
        assert process.stdout is not None
        for chunk in iter(lambda: process.stdout.read(8192), b""):
            log.write(chunk)
            if show_output:
                sys.stdout.buffer.write(chunk)
                sys.stdout.buffer.flush()
        exit_code = process.wait()
    return Run(
        command=command,
        exit_code=exit_code,
        seconds=time.monotonic() - started,
        events=read_events(trace_dir),
        log=log_path,
    )
