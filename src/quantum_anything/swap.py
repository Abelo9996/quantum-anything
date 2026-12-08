"""The swap test.

Run the project's tests once per profile, record which public-key algorithms
were really used each time, then judge:

1. Tests pass under every profile.
2. Each profile used the algorithms it promised and none it ruled out.
3. Switching profile changed what ran. A switch that changes nothing is not a switch.
4. No code path ran exactly the same algorithms under every profile, unless it is on the allow list.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path

from . import algorithms
from .config import Allow, Config, Profile
from .trace import Event, Run, first_error_line, run_traced


@dataclass
class ProfileResult:
    profile: Profile
    run: Run
    missing: list[str] = field(default_factory=list)
    forbidden: list[Event] = field(default_factory=list)
    same_as: str = ""  # name of an earlier profile that ran exactly the same algorithms

    @property
    def same_as_baseline(self) -> bool:
        return bool(self.same_as)

    @property
    def tests_pass(self) -> bool:
        return self.run.exit_code == 0

    @property
    def ok(self) -> bool:
        return (
            self.tests_pass
            and bool(self.run.events)
            and not self.missing
            and not self.forbidden
            and not self.same_as_baseline
        )


@dataclass
class Pinned:
    """A call site that used the same algorithm under every profile."""

    where: str
    func: str
    op: str
    alg: str
    calls: int
    origin: str = ""
    path: tuple = ()
    allowed: str | None = None

    @property
    def family(self) -> str:
        return algorithms.family(self.alg)


def merge(items: list) -> list:
    """Fold paths that differ only in a middle frame into one entry, the way reports show them."""
    merged: dict = {}
    for p in items:
        key = (p.alg, p.op, p.where, p.origin)
        if key in merged:
            first = merged[key]
            merged[key] = Pinned(first.where, first.func, first.op, first.alg, first.calls + p.calls, first.origin, first.path, first.allowed)
        else:
            merged[key] = p
    return list(merged.values())


@dataclass
class SwapResult:
    command: list[str]
    profiles: list[ProfileResult]
    pinned: list[Pinned]
    strict: bool = False

    @property
    def hard_wired(self) -> list[Pinned]:
        """Pinned to an algorithm a quantum computer breaks. Always fails the test."""
        return [p for p in self.pinned if not p.allowed and p.family == algorithms.CLASSICAL]

    @property
    def never_swapped(self) -> list[Pinned]:
        """Pinned to a post-quantum algorithm. Safe today, but not shown to be swappable."""
        return [p for p in self.pinned if not p.allowed and p.family != algorithms.CLASSICAL]

    @property
    def allowed(self) -> list[Pinned]:
        return [p for p in self.pinned if p.allowed]

    @property
    def swapped_paths(self) -> int:
        """Code paths whose algorithms differed between profiles."""
        seen = {
            (event.path_key, event.op)
            for item in self.profiles
            for event in item.run.events
            if algorithms.family(event.alg) != algorithms.UNKNOWN
        }
        return len(seen - {(p.path, p.op) for p in self.pinned})

    @property
    def no_evidence(self) -> bool:
        return all(not result.run.events for result in self.profiles)

    @property
    def agile(self) -> bool:
        if self.no_evidence or not all(result.ok for result in self.profiles):
            return False
        if self.hard_wired:
            return False
        if self.strict and self.never_swapped:
            return False
        return True

    def reasons(self) -> list[str]:
        out = []
        if self.no_evidence:
            for result in self.profiles:
                if not result.tests_pass:
                    out.append(f"{result.profile.name}: {_failed(result.run)}")
            out.append(
                "no public-key operations were observed in any run, so there is nothing to judge. "
                "Check that the command exercises your crypto code and that the runtime is supported."
            )
            return out
        for result in self.profiles:
            name = result.profile.name
            if not result.tests_pass:
                out.append(f"{name}: {_failed(result.run)}")
            if not result.run.events:
                out.append(f"{name}: no public-key operations observed")
            for pattern in result.missing:
                out.append(f"{name}: expected {pattern} but it never ran")
            if result.forbidden:
                algs = ", ".join(sorted({event.alg for event in result.forbidden}))
                out.append(f"{name}: forbidden algorithms ran: {algs}")
            if result.same_as:
                out.append(f"{name}: same algorithms as {result.same_as}, so the switch did nothing")
        if self.hard_wired:
            out.append(f"{len(merge(self.hard_wired))} code path(s) hard-wired to a quantum-vulnerable algorithm")
        if self.strict and self.never_swapped:
            out.append(f"{len(merge(self.never_swapped))} code path(s) never changed algorithm (--strict)")
        return out


def _failed(run: Run) -> str:
    """Why a profile's command failed, with the first error from its output when there is one."""
    text = f"the command exited with code {run.exit_code}"
    error = first_error_line(run.log)
    if error:
        text += f". First error in its output: {error}"
    if run.log is not None:
        try:
            where = Path(run.log).resolve().relative_to(Path.cwd().resolve()).as_posix()
        except ValueError:
            where = str(run.log)
        text += f" (full output: {where})"
    return text


def _allowed(event: Event, allow: list[Allow]) -> str | None:
    for entry in allow:
        if not fnmatchcase(event.alg, entry.alg) or not fnmatchcase(event.where, entry.site):
            continue
        if entry.via and not any(fnmatchcase(frame, entry.via) for frame in event.frames()):
            continue
        return entry.reason
    return None


def judge(config: Config, runs: list[Run], strict: bool = False) -> SwapResult:
    results = [ProfileResult(profile=profile, run=run) for profile, run in zip(config.profiles, runs)]

    for result in results:
        algs = result.run.algorithms
        result.missing = [
            pattern for pattern in result.profile.expect if not any(fnmatchcase(alg, pattern) for alg in algs)
        ]
        result.forbidden = [
            event
            for event in result.run.events
            if any(fnmatchcase(event.alg, pattern) for pattern in result.profile.forbid)
            and not _allowed(event, config.allow)
        ]

    # Every profile has to differ from every earlier one. Comparing with the first only
    # would let a third profile that changes nothing ride on the second.
    for index, result in enumerate(results):
        for earlier in results[:index]:
            if earlier.run.events and result.run.algorithms == earlier.run.algorithms:
                result.same_as = earlier.profile.name
                break

    # A code path is pinned when it ran exactly the same algorithms under every
    # profile. A path is the chain of the project's own frames that led to the
    # call, so a product path and a test that builds old data on purpose stay
    # separate even when they pass through the same line.
    per_profile: list[dict[tuple, dict[str, Event]]] = []
    for result in results:
        paths: dict[tuple, dict[str, Event]] = {}
        for event in result.run.events:
            paths.setdefault((event.path_key, event.op), {})[event.alg] = event
        per_profile.append(paths)

    pinned = []
    if per_profile:
        for key, first in sorted(per_profile[0].items()):
            if not all(key in paths and set(paths[key]) == set(first) for paths in per_profile[1:]):
                continue
            for alg in sorted(first):
                if algorithms.family(alg) == algorithms.UNKNOWN:
                    continue
                event = first[alg]
                pinned.append(
                    Pinned(
                        where=event.where,
                        func=event.where_func,
                        op=event.op,
                        alg=alg,
                        calls=sum(paths[key][alg].n for paths in per_profile),
                        origin=event.origin,
                        path=event.path_key,
                        allowed=_allowed(event, config.allow),
                    )
                )

    return SwapResult(command=config.command, profiles=results, pinned=pinned, strict=strict)


def run_swap(
    config: Config,
    out_root: Path | None = None,
    strict: bool = False,
    show_output: bool = False,
    on_start=None,
) -> SwapResult:
    out_root = out_root or (config.root / ".quantum-anything" / "runs" / time.strftime("%Y%m%d-%H%M%S"))
    runs = []
    for profile in config.profiles:
        if on_start:
            on_start(profile)
        runs.append(
            run_traced(
                config.command,
                root=config.root,
                out_dir=out_root / profile.name,
                extra_env=profile.env,
                show_output=show_output,
            )
        )
    return judge(config, runs, strict=strict)
