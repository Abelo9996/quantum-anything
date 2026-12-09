"""Select npm scoreboard entries for the Actions matrix."""
import json
import os
import re
from pathlib import Path

only = {name.strip() for name in os.environ.get("ONLY", "").split(",") if name.strip()}
packages = json.loads(Path(__file__).with_name("packages.json").read_text(encoding="utf-8"))
revision = os.environ.get("REVISION", "").strip().lower()
if revision and (len(only) != 1 or not re.fullmatch(r"[0-9a-f]{40}", revision)):
    raise SystemExit("A pinned run needs one package in only and its full 40-character commit SHA in revision.")
unknown = only - {package["name"] for package in packages}
if unknown:
    raise SystemExit("Unknown npm scoreboard package: " + ", ".join(sorted(unknown)))

print(json.dumps([
    {"name": p["name"], "slug": p["name"].replace("/", "__"), "revision": revision}
    for p in packages if not only or p["name"] in only
]))
