"""Turn results into text, Markdown and JSON."""

from __future__ import annotations

import shlex

from . import algorithms
from .swap import Pinned, SwapResult
from .swap import merge as _merge
from .trace import Event, Run

_FAMILY_LABEL = {
    algorithms.CLASSICAL: "quantum-vulnerable",
    algorithms.LATTICE: "post-quantum (lattice)",
    algorithms.HASH: "post-quantum (hash)",
    algorithms.CODE: "post-quantum (code)",
    algorithms.HYBRID: "hybrid",
    algorithms.UNKNOWN: "unknown",
}


def _table(rows: list[list[str]], header: list[str]) -> list[str]:
    widths = [len(cell) for cell in header]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))
    lines = ["  ".join(cell.ljust(widths[i]) for i, cell in enumerate(header)).rstrip()]
    lines.append("  ".join("-" * width for width in widths))
    for row in rows:
        lines.append("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)).rstrip())
    return lines


def _sorted_algs(algs) -> list[str]:
    order = [algorithms.CLASSICAL, algorithms.HYBRID, algorithms.LATTICE, algorithms.HASH, algorithms.CODE]
    return sorted(algs, key=lambda a: (order.index(algorithms.family(a)) if algorithms.family(a) in order else 9, a))


# --------------------------------------------------------------------------
# trace
# --------------------------------------------------------------------------

def trace_text(run: Run) -> str:
    lines = []
    if not run.events:
        lines.append("No public-key operations observed.")
        lines.append("Either the command does not exercise crypto code, or it uses a runtime or library")
        lines.append("that quantum-anything does not trace yet. See `quantum-anything trace --help`.")
        return "\n".join(lines)
    by_family: dict[str, list[Event]] = {}
    for event in run.events:
        by_family.setdefault(algorithms.family(event.alg), []).append(event)
    for fam in [algorithms.CLASSICAL, algorithms.HYBRID, algorithms.LATTICE, algorithms.HASH, algorithms.CODE, algorithms.UNKNOWN]:
        events = by_family.get(fam)
        if not events:
            continue
        lines.append(f"{_FAMILY_LABEL[fam]}: {sum(e.n for e in events)} calls at {len({e.where for e in events})} call sites")
        rows = [[e.alg, e.op, str(e.n), e.where, e.where_func] for e in sorted(events, key=lambda e: (e.alg, e.where, e.op))]
        lines.extend("  " + line for line in _table(rows, ["algorithm", "operation", "calls", "where", "function"]))
        lines.append("")
    vulnerable = by_family.get(algorithms.CLASSICAL, [])
    lines.append(
        f"{len({e.where for e in vulnerable})} call site(s) use quantum-vulnerable algorithms."
        if vulnerable
        else "No quantum-vulnerable public-key operations observed."
    )
    return "\n".join(lines)


def trace_json(run: Run) -> dict:
    return {
        "command": run.command,
        "exit_code": run.exit_code,
        "seconds": round(run.seconds, 3),
        "events": [_event_json(event) for event in run.events],
    }


def _event_json(event: Event) -> dict:
    return {
        "algorithm": event.alg,
        "family": algorithms.family(event.alg),
        "operation": event.op,
        "calls": event.n,
        "where": event.where,
        "function": event.where_func,
        "library": event.lib,
        "library_site": event.site,
        "path": [f"{where} {func}" for where, func in event.chain],
        "runtime": event.runtime,
    }


# --------------------------------------------------------------------------
# swap
# --------------------------------------------------------------------------

def _profile_rows(result: SwapResult) -> list[list[str]]:
    rows = []
    for item in result.profiles:
        algs = _sorted_algs(a for a in item.run.algorithms if algorithms.family(a) != algorithms.UNKNOWN)
        rows.append(
            [
                item.profile.name,
                "pass" if item.tests_pass else f"FAIL ({item.run.exit_code})",
                f"{item.run.seconds:.1f}s",
                ", ".join(algs) or "(none observed)",
            ]
        )
    return rows


_PINNED_HEADER = ["algorithm", "operation", "where", "function", "calls", "reached from"]


def _pinned_rows(items: list[Pinned]) -> list[list[str]]:
    return [[p.alg, p.op, p.where, p.func, str(p.calls), p.origin] for p in _merge(items)]


def swap_text(result: SwapResult) -> str:
    lines = [f"command: {shlex.join(result.command)}", ""]
    lines.extend(_table(_profile_rows(result), ["profile", "tests", "time", "public-key algorithms that ran"]))
    lines.append("")
    if result.hard_wired:
        lines.append("Hard-wired: same quantum-vulnerable algorithm under every profile")
        lines.extend("  " + line for line in _table(_pinned_rows(result.hard_wired), _PINNED_HEADER))
        lines.append("")
    if result.never_swapped:
        lines.append("Never swapped: post-quantum, but the same algorithm under every profile")
        lines.extend("  " + line for line in _table(_pinned_rows(result.never_swapped), _PINNED_HEADER))
        lines.append("")
    if result.allowed:
        lines.append("Allowed to stay fixed")
        for item in _merge(result.allowed):
            lines.append(f"  {item.alg} {item.op} at {item.where}: {item.allowed}")
        lines.append("")
    if result.agile:
        lines.append(
            f"AGILE: tests pass under {len(result.profiles)} algorithm sets and {result.swapped_paths} code path(s) changed algorithm."
        )
    else:
        lines.append("NOT AGILE")
        for reason in result.reasons():
            lines.append(f"  - {reason}")
    return "\n".join(lines)


def _md_table(rows: list[list[str]], header: list[str]) -> list[str]:
    def cell(text: str) -> str:
        return text.replace("|", "\\|")

    lines = ["| " + " | ".join(header) + " |", "|" + "|".join(" --- " for _ in header) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(cell(c) for c in row) + " |")
    return lines


def swap_markdown(result: SwapResult) -> str:
    verdict = "AGILE" if result.agile else "NOT AGILE"
    lines = [f"# Swap test: {verdict}", "", f"Command: `{shlex.join(result.command)}`", ""]
    lines.extend(_md_table(_profile_rows(result), ["Profile", "Tests", "Time", "Public-key algorithms that ran"]))
    lines.append("")
    if result.agile:
        lines.append(f"{result.swapped_paths} code path(s) changed algorithm when the profile changed.")
        lines.append("")
    if not result.agile:
        lines.append("## Why it failed")
        lines.append("")
        lines.extend(f"- {reason}" for reason in result.reasons())
        lines.append("")
    if result.hard_wired:
        lines.append("## Hard-wired code paths")
        lines.append("")
        lines.append("These ran the same quantum-vulnerable algorithm under every profile.")
        lines.append("")
        rows = [[f"`{p.alg}`", p.op, f"`{p.where}`", f"`{p.func}`", str(p.calls), f"`{p.origin}`" if p.origin else ""] for p in _merge(result.hard_wired)]
        lines.extend(_md_table(rows, ["Algorithm", "Operation", "Where", "Function", "Calls", "Reached from"]))
        lines.append("")
    if result.never_swapped:
        lines.append("## Never swapped")
        lines.append("")
        lines.append("Post-quantum, but the same algorithm under every profile, so a swap is unproven here.")
        lines.append("")
        rows = [[f"`{p.alg}`", p.op, f"`{p.where}`", f"`{p.func}`", str(p.calls), f"`{p.origin}`" if p.origin else ""] for p in _merge(result.never_swapped)]
        lines.extend(_md_table(rows, ["Algorithm", "Operation", "Where", "Function", "Calls", "Reached from"]))
        lines.append("")
    if result.allowed:
        lines.append("## Allowed to stay fixed")
        lines.append("")
        lines.extend(f"- `{p.alg}` {p.op} at `{p.where}`: {p.allowed}" for p in _merge(result.allowed))
        lines.append("")
    lines.append("Produced by quantum-anything from what ran, not from what the source code says.")
    return "\n".join(lines) + "\n"


def swap_json(result: SwapResult) -> dict:
    def pinned(items):
        return [
            {
                "algorithm": p.alg,
                "family": p.family,
                "operation": p.op,
                "where": p.where,
                "function": p.func,
                "calls": p.calls,
                "reached_from": p.origin,
                "allowed": p.allowed,
            }
            for p in items
        ]

    return {
        "agile": result.agile,
        "reasons": result.reasons(),
        "command": result.command,
        "profiles": [
            {
                "name": item.profile.name,
                "env": item.profile.env,
                "tests_pass": item.tests_pass,
                "exit_code": item.run.exit_code,
                "seconds": round(item.run.seconds, 3),
                "algorithms": _sorted_algs(item.run.algorithms),
                "missing": item.missing,
                "forbidden": [_event_json(event) for event in item.forbidden],
                "same_as_baseline": item.same_as_baseline,
                "same_as": item.same_as,
                "events": [_event_json(event) for event in item.run.events],
                "log": str(item.run.log) if item.run.log else None,
            }
            for item in result.profiles
        ],
        "hard_wired": pinned(result.hard_wired),
        "never_swapped": pinned(result.never_swapped),
        "allowed": pinned(result.allowed),
    }
