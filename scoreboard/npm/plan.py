"""Print the packages to run as a JSON list for the workflow matrix. ONLY narrows it to a comma-separated set."""

import json
import os
from pathlib import Path

only = [name.strip() for name in os.environ.get("ONLY", "").split(",") if name.strip()]
packages = json.loads(Path(__file__).with_name("packages.json").read_text(encoding="utf-8"))
print(json.dumps([{"name": p["name"], "slug": p["name"].replace("/", "__")} for p in packages if not only or p["name"] in only]))
