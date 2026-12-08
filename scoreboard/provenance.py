"""Record the UTC date and, when available, the Actions run that produced a result."""

import os
from datetime import datetime, timezone


def run_provenance() -> dict[str, str]:
    result = {"measured_on": datetime.now(timezone.utc).date().isoformat()}
    repo = os.environ.get("GITHUB_REPOSITORY")
    run_id = os.environ.get("GITHUB_RUN_ID")
    if os.environ.get("GITHUB_ACTIONS") == "true" and repo and run_id:
        result["run_url"] = f"https://github.com/{repo}/actions/runs/{run_id}"
    return result
