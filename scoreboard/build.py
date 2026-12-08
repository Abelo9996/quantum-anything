"""Turn scoreboard/results/*.json into SCOREBOARD.md and scoreboard/data.json."""

from __future__ import annotations

import json
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

PQ = ("lattice", "hash", "code", "hybrid")


def load() -> list[dict]:
    return [json.loads(path.read_text()) for path in sorted((HERE / "results").glob("*.json"))]


def bucket(row: dict) -> str:
    if row["status"] not in ("traced", "timed out, partial"):
        return "not measured"
    families = row.get("calls_by_family") or {}
    if any(families.get(f) for f in PQ):
        return "post-quantum"
    if families.get("classical"):
        return "classical only"
    return "no public-key operations seen"


def link(row: dict) -> str:
    return f"[{row['name']}](https://github.com/{row['repo']})"


def main() -> None:
    rows = load()
    for row in rows:
        row["bucket"] = bucket(row)
    measured = [r for r in rows if r["bucket"] != "not measured"]
    with_keys = [r for r in measured if r["bucket"] in ("post-quantum", "classical only")]
    pq = [r for r in measured if r["bucket"] == "post-quantum"]
    classical = [r for r in measured if r["bucket"] == "classical only"]
    none = [r for r in measured if r["bucket"] == "no public-key operations seen"]
    failed = [r for r in rows if r["bucket"] == "not measured"]
    by_rank = lambda r: r.get("rank") or 10**9  # noqa: E731

    lines = [
        "# Post-quantum scoreboard for Python packages",
        "",
        f"**{len(pq)} of {len(with_keys)}** widely downloaded Python packages ran a post-quantum algorithm in their own test suite.",
        "",
        "Every package here is among the most downloaded on PyPI and depends on the `cryptography` library. "
        "For each one, quantum-anything cloned the project, installed it, ran its tests with a probe attached, "
        "and counted the public-key operations that really executed.",
        "",
        f"Measured {time.strftime('%Y-%m-%d')} on GitHub-hosted Linux runners. Reproduce it with the `scoreboard` workflow in this repository.",
        "",
        "## What this is and is not",
        "",
        "- It reports what each project's tests executed on that day, at the commit shown.",
        "- It is **not a security rating**. A package can support post-quantum algorithms without testing them, "
        "can leave the choice to its users, or can have no reason to use public-key cryptography in the first place.",
        "- \"Classical only\" means the tests exercised RSA, elliptic curves or Diffie-Hellman and nothing post-quantum. "
        "Often that is because no standard exists yet for what the package does.",
        "- Only operations made through the `cryptography` library and Python's `ssl` module are seen.",
        "",
    ]

    def table(items: list[dict], with_pq: bool) -> None:
        header = "| package | PyPI rank | commit | tests | public-key calls | call sites |" + (" post-quantum calls | algorithms |" if with_pq else "")
        lines.append(header)
        lines.append("|---|---|---|---|---|---|" + ("---|---|" if with_pq else ""))
        for r in sorted(items, key=by_rank):
            families = r.get("calls_by_family") or {}
            base = f"| {link(r)} | {r.get('rank') or ''} | `{r.get('commit', '')}` | {r.get('test_summary') or r['status']} | {r.get('public_key_calls', 0):,} | {r.get('call_sites', 0)} |"
            if with_pq:
                count = sum(families.get(f, 0) for f in PQ)
                base += f" {count:,} | {', '.join(r.get('post_quantum_algorithms') or [])} |"
            lines.append(base)
        lines.append("")

    if pq:
        lines += ["## Ran post-quantum algorithms", ""]
        table(pq, True)
    if classical:
        lines += ["## Classical only", ""]
        table(classical, False)
    if none:
        lines += ["## No public-key operations seen", "", "These depend on `cryptography`, but their tests made no public-key call that the probe can see (for example they only hash, or only encrypt with shared keys).", ""]
        lines.append(", ".join(link(r) for r in sorted(none, key=by_rank)))
        lines.append("")
    if failed:
        lines += ["## Not measured", "", "The automatic setup could not install these or run their tests. They are listed so the denominator stays honest.", ""]
        lines.append("| package | PyPI rank | what happened |")
        lines.append("|---|---|---|")
        for r in sorted(failed, key=by_rank):
            lines.append(f"| {link(r)} | {r.get('rank') or ''} | {r['status']} |")
        lines.append("")

    (ROOT / "SCOREBOARD.md").write_text("\n".join(lines))
    slim = [{k: v for k, v in r.items() if k != "steps"} for r in rows]
    (HERE / "data.json").write_text(json.dumps({"measured": time.strftime("%Y-%m-%d"), "packages": slim}, indent=1) + "\n")
    print(f"post-quantum {len(pq)}, classical only {len(classical)}, no public-key {len(none)}, not measured {len(failed)}")


if __name__ == "__main__":
    main()
