"""Turn the result files into SCOREBOARD.md (PyPI) and SCOREBOARD-NPM.md (npm), with their pictures and data."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

PQ = ("lattice", "hash", "code", "hybrid")
EMPTY_HEADLINE = "No qualifying public-key measurements"

PYTHON = {
    "results": HERE / "results",
    "out": ROOT / "SCOREBOARD.md",
    "svg": ROOT / "docs" / "assets" / "scoreboard.svg",
    "data": HERE / "data.json",
    "language": "Python",
    "rank": "PyPI rank",
    "workflow": "scoreboard",
    "intro": "Every package here is among the most downloaded on PyPI and depends on the `cryptography` library. ",
    "seen": "- Only operations made through the `cryptography` library and Python's `ssl` module are seen.",
    "none": "These depend on `cryptography`, but their tests made no public-key call that the probe can see (for example they only hash, or only encrypt with shared keys).",
    "tls": "Their tests opened TLS connections and made no other public-key call. Python 3.13 does not expose which key exchange a connection used, so these are not counted either way.",
    "tile_note": "the most downloaded Python packages that use the cryptography library",
}
NPM = {
    "results": HERE / "npm" / "results",
    "out": ROOT / "SCOREBOARD-NPM.md",
    "svg": ROOT / "docs" / "assets" / "scoreboard-npm.svg",
    "data": HERE / "npm" / "data.json",
    "language": "JavaScript",
    "rank": "npm rank",
    "workflow": "scoreboard-npm",
    "intro": "Every package here is among the 10,000 most downloaded on npm and its published code calls a public-key function of Node.js. ",
    "seen": "- Only operations made through Node's built-in crypto (`node:crypto`, WebCrypto) are seen. Crypto written in pure JavaScript, such as the noble libraries and node-forge, is invisible to the probe.\n"
    "- TLS connections are listed apart and do not count. Node.js picks the key exchange itself (Node.js 26 agrees on a hybrid post-quantum one with servers that offer it), so a test that opens a connection says something about Node.js, not about the package.",
    "none": "Their published code calls a public-key function, but their tests made no such call through Node's built-in crypto (for example the call sits in a code path the tests skip, or the work is done in pure JavaScript).",
    "tls": "Their tests opened TLS connections and made no other public-key call.",
    "tile_note": "the most downloaded npm packages that call a public-key function of Node.js",
}


def load(eco: dict) -> list[dict]:
    return [json.loads(path.read_text(encoding="utf-8")) for path in sorted(eco["results"].glob("*.json"))]


def counts(summary: str) -> dict:
    found = {word.rstrip("s"): int(number) for number, word in re.findall(r"(\d+) (passed|failed|errors?)\b", summary or "")}
    broken = re.search(r"(\d+) test files failed", summary or "")
    if broken:  # every file that did not load hides an unknown number of tests
        found["error"] = found.get("error", 0) + int(broken.group(1)) * max(found.get("passed", 0), 1)
    return found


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
        # Python records include TLS in family totals. Node records count it separately.
        operations = row.get("operations") or []
        if operations and all(op.get("operation") == "tls-handshake" for op in operations):
            return "TLS only"
        return "unclassified public-key operations"
    if row.get("tls_handshakes"):
        return "TLS only"
    return "no public-key operations seen"


def why_not(row: dict) -> str:
    if row["status"] not in ("traced", "timed out, partial"):
        return row["status"]
    return "its tests did not run cleanly here: " + (row.get("test_summary") or "no summary")


def link(row: dict, eco: dict) -> str:
    package = f"[{row['name']}](https://github.com/{row['repo']})"
    filename = row["name"].replace("/", "__") + ".json"
    record = (eco["results"] / filename).relative_to(eco["out"].parent)
    return f"{package} ([record]({record.as_posix()}))"


def tiles(pq: list[dict], classical: list[dict], no_keys: list[dict], eco: dict, period: str, coverage: str) -> str:
    """One tile per package: the picture of the table."""
    by_rank = lambda r: r.get("rank") or 10**9  # noqa: E731
    items = [(r, True) for r in sorted(pq, key=by_rank)] + [(r, False) for r in sorted(classical, key=by_rank)]
    columns, tile_w, tile_h, gap, pad, top = 4, 286, 58, 12, 40, 132
    rows = -(-len(items) // columns)
    width = pad * 2 + columns * tile_w + (columns - 1) * gap
    height = top + rows * (tile_h + gap) + pad
    font = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"
    count = f"{len(pq)} of {len(items)}"
    claim = "ran a post-quantum algorithm in their own tests"
    if items:
        label = f"{count} widely downloaded {eco['language']} packages {claim}"
        title = f'<tspan fill="#5eead4">{count}</tspan> {claim}'
        subtitle = eco["tile_note"]
    else:
        label = f"{EMPTY_HEADLINE} in {coverage}"
        title = EMPTY_HEADLINE
        subtitle = f"{eco['language']} · {coverage}"
    control_note = ""
    if no_keys:
        names = ", ".join(row["name"] for row in sorted(no_keys, key=by_rank))
        controls = names if len(names) <= 65 else f"{len(no_keys)} packages"
        control_note = f"No public-key calls observed in qualifying tests: {controls}"
        label += ". " + control_note
        height += 28
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(label, quote=True)}">',
        '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0b1022"/><stop offset="1" stop-color="#1b1446"/></linearGradient></defs>',
        f'<rect width="{width}" height="{height}" rx="18" fill="url(#bg)"/>',
        f'<g font-family="{font}">',
        f'<text x="{pad}" y="62" font-size="34" font-weight="700" fill="#e6e9f5">{title}</text>',
        f'<text x="{pad}" y="96" font-size="16" fill="#8088b0">{subtitle} · {html.escape(period)}</text>',
    ]
    for index, (row, is_pq) in enumerate(items):
        x = pad + (index % columns) * (tile_w + gap)
        y = top + (index // columns) * (tile_h + gap)
        if is_pq:
            fill, stroke, name_color, note_color = "#5eead4", "#5eead4", "#e6fffb", "#5eead4"
            algorithms = row.get("post_quantum_algorithms") or []
            full_note = ", ".join(algorithms) or "post-quantum observed"
            # The tile has 258px for 12px monospace text (about 35 characters).
            note = full_note if len(full_note) <= 35 else f"{len(algorithms)} post-quantum algorithm{'s' if len(algorithms) != 1 else ''}"
            opacity = "0.14"
        else:
            fill, stroke, name_color, note_color = "#ffffff", "#ffffff", "#c7cbe6", "#8088b0"
            full_note = note = "classical only"
            opacity = "0.05"
        out.append(f'<g><title>{html.escape(row["name"])}: {html.escape(full_note)}</title>')
        out.append(f'<rect x="{x}" y="{y}" width="{tile_w}" height="{tile_h}" rx="10" fill="{fill}" fill-opacity="{opacity}" stroke="{stroke}" stroke-opacity="{"0.55" if is_pq else "0.14"}"/>')
        out.append(f'<text x="{x + 14}" y="{y + 24}" font-size="15" font-weight="600" fill="{name_color}">{html.escape(row["name"])}</text>')
        out.append(f'<text x="{x + 14}" y="{y + 44}" font-size="12" fill="{note_color}">{html.escape(note)}</text></g>')
    if control_note:
        out.append(f'<text x="{pad}" y="{height - pad}" font-size="16" fill="#c7cbe6">{html.escape(control_note)}</text>')
    out.append("</g></svg>")
    return "\n".join(out) + "\n"


def build(eco: dict) -> None:
    rows = load(eco)
    if not rows:
        return
    for row in rows:
        row["bucket"] = bucket(row)
    measured = [r for r in rows if r["bucket"] != "not measured"]
    with_keys = [r for r in measured if r["bucket"] in ("post-quantum", "classical only")]
    pq = [r for r in measured if r["bucket"] == "post-quantum"]
    classical = [r for r in measured if r["bucket"] == "classical only"]
    none = [r for r in measured if r["bucket"] == "no public-key operations seen"]
    unclassified = [r for r in measured if r["bucket"] == "unclassified public-key operations"]
    tls_only = [r for r in measured if r["bucket"] == "TLS only"]
    failed = [r for r in rows if r["bucket"] == "not measured"]
    by_rank = lambda r: r.get("rank") or 10**9  # noqa: E731

    dates = sorted({r["measured_on"] for r in rows if r.get("measured_on")})
    undated = sum(not r.get("measured_on") for r in rows)
    if not dates:
        period = "Measurement dates unavailable"
    else:
        span = dates[0] if len(dates) == 1 else f"{dates[0]} to {dates[-1]}"
        period = f"Measured {span} UTC"
        if undated:
            period += f" ({undated} undated)"
    sources = sorted({r["run_url"] for r in rows if re.fullmatch(
        r"https://github\.com/[\w.-]+/[\w.-]+/actions/runs/\d+", r.get("run_url", "")
    )})
    source_links = ", ".join(f"[run {url.rsplit('/', 1)[-1]}]({url})" for url in sources)

    coverage = f"{len(rows)} package record" + ("" if len(rows) == 1 else "s")
    headline = (
        f"**{len(pq)} of {len(with_keys)}** widely downloaded {eco['language']} packages ran a post-quantum algorithm in their own test suite."
        if with_keys else f"**{EMPTY_HEADLINE}.**"
    )

    lines = [
        f"# Post-quantum scoreboard for {eco['language']} packages",
        "",
        headline,
        "",
        f"Of {coverage} in this build, {len(with_keys)} had a qualifying test run that exercised a classical or post-quantum public-key algorithm. "
        "These packages form the headline denominator. A traced or partially timed-out run qualifies when at least one test passed and the number of passes is at least the total of failures and errors. Each record below links to the saved measurement.",
        "",
        eco["intro"] + "For each one, quantum-anything cloned the project, installed it, ran its tests with a probe attached, "
        "and counted the public-key operations that really executed.",
        "",
        f"{period}. Reproduce it with the `{eco['workflow']}` workflow in this repository.",
        *([f"GitHub Actions recorded these results in {source_links}."] if sources else []),
        "",
        "## What this is and is not",
        "",
        "- It reports what each project's tests executed at the commit shown.",
        "- It is **not a security rating**. A package can support post-quantum algorithms without testing them, "
        "can leave the choice to its users, or can have no reason to use public-key cryptography in the first place.",
        "- \"Classical only\" means the probe observed classical public-key operations and identified no post-quantum calls. "
        "Often that is because no standard exists yet for what the package does.",
        eco["seen"],
        *(["- When npm reports failed test files, each file adds an error count equal to the number of passing tests (at least one)."] if eco is NPM else []),
        "",
    ]

    def table(items: list[dict], with_pq: bool) -> None:
        header = f"| package | {eco['rank']} | commit | tests | public-key calls | call sites |" + (" post-quantum calls | algorithms |" if with_pq else "")
        lines.append(header)
        lines.append("|---|---|---|---|---|---|" + ("---|---|" if with_pq else ""))
        for r in sorted(items, key=by_rank):
            families = r.get("calls_by_family") or {}
            base = f"| {link(r, eco)} | {r.get('rank') or ''} | `{r.get('commit', '')}` | {r.get('test_summary') or r['status']} | {r.get('public_key_calls', 0):,} | {r.get('call_sites', 0)} |"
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
        lines += ["## No public-key operations seen", "", eco["none"], ""]
        lines.append(", ".join(link(r, eco) for r in sorted(none, key=by_rank)))
        lines.append("")
    if unclassified:
        lines += ["## Unclassified public-key operations", "",
                  "The trace did not identify a classical or post-quantum family. These records are outside the headline denominator.", ""]
        lines.append(", ".join(link(r, eco) for r in sorted(unclassified, key=by_rank)))
        lines.append("")
    if tls_only:
        lines += ["## TLS connections only", "", eco["tls"], ""]
        lines.append(", ".join(link(r, eco) for r in sorted(tls_only, key=by_rank)))
        lines.append("")
    if failed:
        lines += ["## Not measured", "", "These runs ended before a trace was available or their test results fell below the inclusion threshold above. The records retain any calls observed.", ""]
        lines.append(f"| package | {eco['rank']} | what happened |")
        lines.append("|---|---|---|")
        for r in sorted(failed, key=by_rank):
            lines.append(f"| {link(r, eco)} | {r.get('rank') or ''} | {why_not(r)} |")
        lines.append("")

    with_tls = [r for r in measured if r.get("tls_handshakes")]
    if with_tls:
        lines += [
            "## TLS connections opened by the tests",
            "",
            "Listed for information and not counted above. The key exchange is whatever Node.js and the server at the other end agreed on.",
            "",
            "| package | handshakes | key exchange |",
            "|---|---|---|",
        ]
        for r in sorted(with_tls, key=by_rank):
            groups = ", ".join(f"{name.replace('TLS-', '')} ({count:,})" for name, count in r["tls_handshakes"].items())
            lines.append(f"| {link(r, eco)} | {sum(r['tls_handshakes'].values()):,} | {groups} |")
        lines.append("")

    eco["out"].write_text("\n".join(lines), encoding="utf-8")
    eco["svg"].write_text(tiles(pq, classical, none, eco, period, coverage), encoding="utf-8")
    slim = [{k: v for k, v in r.items() if k != "steps"} for r in rows]
    data = {"measured": dates[0] if len(dates) == 1 and not undated else None, "measurement_dates": dates, "packages": slim}
    eco["data"].write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    print(f"{eco['language']}: post-quantum {len(pq)}, classical only {len(classical)}, no public-key {len(none)}, not measured {len(failed)}")


def main() -> None:
    build(PYTHON)
    build(NPM)


if __name__ == "__main__":
    main()
