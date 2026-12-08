"""Turn scoreboard/results/*.json into SCOREBOARD.md and scoreboard/data.json."""

from __future__ import annotations

import html
import json
import re
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

PQ = ("lattice", "hash", "code", "hybrid")


def load() -> list[dict]:
    return [json.loads(path.read_text()) for path in sorted((HERE / "results").glob("*.json"))]


def counts(summary: str) -> dict:
    return {word.rstrip("s"): int(number) for number, word in re.findall(r"(\d+) (passed|failed|errors?)\b", summary or "")}


def tests_ran(row: dict) -> bool:
    """A run counts when tests passed and the failures do not outnumber them."""
    found = counts(row.get("test_summary", ""))
    return found.get("passed", 0) > 0 and found.get("failed", 0) + found.get("error", 0) <= found.get("passed", 0)


def bucket(row: dict) -> str:
    if row["status"] not in ("traced", "timed out, partial") or not tests_ran(row):
        return "not measured"
    families = row.get("calls_by_family") or {}
    if any(families.get(f) for f in PQ):
        return "post-quantum"
    if families.get("classical"):
        return "classical only"
    if families.get("unknown"):
        return "TLS only"
    return "no public-key operations seen"


def why_not(row: dict) -> str:
    if row["status"] not in ("traced", "timed out, partial"):
        return row["status"]
    return "its tests did not run cleanly here: " + (row.get("test_summary") or "no summary")


def link(row: dict) -> str:
    return f"[{row['name']}](https://github.com/{row['repo']})"


def tiles(pq: list[dict], classical: list[dict]) -> str:
    """One tile per package: the picture of the table."""
    by_rank = lambda r: r.get("rank") or 10**9  # noqa: E731
    items = [(r, True) for r in sorted(pq, key=by_rank)] + [(r, False) for r in sorted(classical, key=by_rank)]
    columns, tile_w, tile_h, gap, pad, top = 4, 286, 58, 12, 40, 132
    rows = -(-len(items) // columns)
    width = pad * 2 + columns * tile_w + (columns - 1) * gap
    height = top + rows * (tile_h + gap) + pad
    font = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{len(pq)} of {len(items)} widely downloaded Python packages ran a post-quantum algorithm in their own tests">',
        '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0b1022"/><stop offset="1" stop-color="#1b1446"/></linearGradient></defs>',
        f'<rect width="{width}" height="{height}" rx="18" fill="url(#bg)"/>',
        f'<g font-family="{font}">',
        f'<text x="{pad}" y="62" font-size="34" font-weight="700" fill="#e6e9f5"><tspan fill="#5eead4">{len(pq)} of {len(items)}</tspan> ran a post-quantum algorithm in their own tests</text>',
        f'<text x="{pad}" y="96" font-size="16" fill="#8088b0">the most downloaded Python packages that use the cryptography library, measured {time.strftime("%Y-%m-%d")}</text>',
    ]
    for index, (row, is_pq) in enumerate(items):
        x = pad + (index % columns) * (tile_w + gap)
        y = top + (index // columns) * (tile_h + gap)
        if is_pq:
            fill, stroke, name_color, note_color = "#5eead4", "#5eead4", "#e6fffb", "#5eead4"
            note = ", ".join(row.get("post_quantum_algorithms") or [])
            note = note if len(note) <= 30 else note[:28] + ".."
            opacity = "0.14"
        else:
            fill, stroke, name_color, note_color = "#ffffff", "#ffffff", "#c7cbe6", "#8088b0"
            note = "classical only"
            opacity = "0.05"
        out.append(f'<rect x="{x}" y="{y}" width="{tile_w}" height="{tile_h}" rx="10" fill="{fill}" fill-opacity="{opacity}" stroke="{stroke}" stroke-opacity="{"0.55" if is_pq else "0.14"}"/>')
        out.append(f'<text x="{x + 14}" y="{y + 24}" font-size="15" font-weight="600" fill="{name_color}">{html.escape(row["name"])}</text>')
        out.append(f'<text x="{x + 14}" y="{y + 44}" font-size="12" fill="{note_color}">{html.escape(note)}</text>')
    out.append("</g></svg>")
    return "\n".join(out) + "\n"


def main() -> None:
    rows = load()
    for row in rows:
        row["bucket"] = bucket(row)
    measured = [r for r in rows if r["bucket"] != "not measured"]
    with_keys = [r for r in measured if r["bucket"] in ("post-quantum", "classical only")]
    pq = [r for r in measured if r["bucket"] == "post-quantum"]
    classical = [r for r in measured if r["bucket"] == "classical only"]
    none = [r for r in measured if r["bucket"] == "no public-key operations seen"]
    tls_only = [r for r in measured if r["bucket"] == "TLS only"]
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
    if tls_only:
        lines += ["## TLS connections only", "", "Their tests opened TLS connections and made no other public-key call. Python 3.13 does not expose which key exchange a connection used, so these are not counted either way.", ""]
        lines.append(", ".join(link(r) for r in sorted(tls_only, key=by_rank)))
        lines.append("")
    if failed:
        lines += ["## Not measured", "", "The automatic setup could not install these or run their tests. They are listed so the denominator stays honest.", ""]
        lines.append("| package | PyPI rank | what happened |")
        lines.append("|---|---|---|")
        for r in sorted(failed, key=by_rank):
            lines.append(f"| {link(r)} | {r.get('rank') or ''} | {why_not(r)} |")
        lines.append("")

    (ROOT / "SCOREBOARD.md").write_text("\n".join(lines))
    (ROOT / "docs" / "assets" / "scoreboard.svg").write_text(tiles(pq, classical))
    slim = [{k: v for k, v in r.items() if k != "steps"} for r in rows]
    (HERE / "data.json").write_text(json.dumps({"measured": time.strftime("%Y-%m-%d"), "packages": slim}, indent=1) + "\n")
    print(f"post-quantum {len(pq)}, classical only {len(classical)}, no public-key {len(none)}, not measured {len(failed)}")


if __name__ == "__main__":
    main()
