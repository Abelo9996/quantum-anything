"""Find the widely downloaded npm packages whose published code calls a public-key function.

    python scoreboard/npm/find_candidates.py [--top 2500] [--out scoreboard/npm/candidates.json]

Node.js ships its crypto, so there is no dependency to look for the way the
Python scoreboard looks for `cryptography`. This reads the code instead: it
downloads the latest published tarball of each package and looks for calls to
the public-key functions of node:crypto and WebCrypto.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
import tarfile
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LIST_COMMIT = "caacc11"  # wooorm/npm-high-impact 1.14.0, 2026-12-07
LIST_URL = f"https://raw.githubusercontent.com/wooorm/npm-high-impact/{LIST_COMMIT}/lib/top-download.js"
MAX_TARBALL = 60 * 1024 * 1024
MAX_FILE = 8 * 1024 * 1024
SOURCE = (".js", ".cjs", ".mjs", ".ts", ".cts", ".mts")
DECLARATIONS = (".d.ts", ".d.cts", ".d.mts")
CALLS = re.compile(
    rb"\b(generateKeyPair(?:Sync)?|createSign|createVerify|publicEncrypt|privateDecrypt|privateEncrypt|publicDecrypt"
    rb"|createECDH|createDiffieHellman(?:Group)?|getDiffieHellman|diffieHellman|encapsulate|decapsulate)\s*\("
    rb"|\bcrypto\.(sign|verify)\s*\("
    rb"|\bsubtle\s*\.\s*(sign|verify|generateKey|deriveBits|deriveKey|wrapKey|unwrapKey)\s*\("
)


def fetch(url: str, limit: int | None = None) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "scoreboard-select"})
    with urllib.request.urlopen(request, timeout=60) as response:
        data = response.read(limit + 1) if limit else response.read()
    if limit and len(data) > limit:
        raise ValueError("too large")
    return data


def repo_of(meta: dict) -> str:
    repo = meta.get("repository") or {}
    url = repo.get("url", "") if isinstance(repo, dict) else str(repo)
    match = re.search(r"github\.com[:/]+([^/\s]+/[^/\s#]+?)(?:\.git)?(?:[#/].*)?$", url)
    return match.group(1) if match else ""


def inspect(rank: int, name: str) -> dict:
    row: dict = {"name": name, "rank": rank}
    try:
        meta = json.loads(fetch(f"https://registry.npmjs.org/{urllib.parse.quote(name, safe='@')}/latest"))
        row["version"] = meta.get("version")
        row["repo"] = repo_of(meta)
        directory = (meta.get("repository") or {}).get("directory") if isinstance(meta.get("repository"), dict) else None
        if directory:
            row["subdir"] = directory
        blob = fetch(meta["dist"]["tarball"], MAX_TARBALL)
    except ValueError:
        row["skipped"] = "tarball over 60 MB"
        return row
    except Exception as error:  # a package that cannot be fetched is reported, not dropped
        row["skipped"] = f"{type(error).__name__}: {error}"[:120]
        return row
    found: dict = {}
    files = 0
    try:
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as archive:
            for member in archive:
                if not member.isfile() or not member.name.endswith(SOURCE) or member.name.endswith(DECLARATIONS) or member.size > MAX_FILE:
                    continue
                handle = archive.extractfile(member)
                if handle is None:
                    continue
                hits = {next(g for g in m.groups() if g).decode() for m in CALLS.finditer(handle.read())}
                if hits:
                    files += 1
                    for hit in hits:
                        found[hit] = found.get(hit, 0) + 1
    except (tarfile.TarError, OSError, EOFError) as error:
        row["skipped"] = f"unreadable tarball: {error}"[:120]
        return row
    row["calls"] = dict(sorted(found.items()))
    row["files"] = files
    return row


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--top", type=int, default=2500)
    parser.add_argument("--out", default=str(Path(__file__).with_name("candidates.json")))
    args = parser.parse_args()
    names = re.findall(r"^\s*'([^']+)',?\s*$", fetch(LIST_URL).decode(), re.M)[: args.top]
    with ThreadPoolExecutor(max_workers=12) as pool:
        rows = list(pool.map(lambda pair: inspect(*pair), enumerate(names, start=1)))
    skipped = [row for row in rows if row.get("skipped")]
    hits = [row for row in rows if row.get("calls")]
    out = {"list": LIST_URL, "considered": len(rows), "skipped": skipped, "candidates": hits}
    Path(args.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(f"{len(rows)} packages read, {len(hits)} call a public-key function, {len(skipped)} could not be read", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
