import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


SCOREBOARD = Path(__file__).resolve().parents[1] / "scoreboard"
RUN_URL = "https://github.com/Abelo9996/quantum-anything/actions/runs/17"


@pytest.mark.parametrize(("recorded", "label", "single"), [
    (["2026-12-01"], "Measured 2026-12-01 UTC", "2026-12-01"),
    (["2026-12-02", "2026-12-01", None], "Measured 2026-12-01 to 2026-12-02 UTC (1 undated)", None),
    ([None], "Measurement dates unavailable", None),
])
def test_scoreboard_rebuild_uses_saved_dates(tmp_path, recorded, label, single):
    builder = tmp_path / "scoreboard" / "build.py"
    results = builder.parent / "results"
    results.mkdir(parents=True)
    (tmp_path / "docs" / "assets").mkdir(parents=True)
    shutil.copyfile(SCOREBOARD / "build.py", builder)
    for index, day in enumerate(recorded):
        row = {"name": f"demo-{index}", "repo": "example/demo", "status": "traced", "test_summary": "2 passed"}
        if day:
            row.update(measured_on=day, run_url=RUN_URL)
        (results / f"demo-{index}.json").write_text(json.dumps(row))

    outputs = []
    for zone in ("UTC", "Pacific/Kiritimati"):
        subprocess.run([sys.executable, str(builder)], cwd=tmp_path, env=dict(os.environ, TZ=zone), check=True)
        paths = ["SCOREBOARD.md", "docs/assets/scoreboard.svg", "scoreboard/data.json"]
        outputs.append([(tmp_path / p).read_text(encoding="utf-8") for p in paths])
    assert outputs[0] == outputs[1]
    report, svg, raw = outputs[0]
    assert "No qualifying public-key measurements" in report and "No qualifying public-key measurements" in svg
    assert "0 of 0" not in report and "0 of 0" not in svg
    assert "No public-key calls observed in qualifying tests: demo-0" in svg
    assert label in report and label in svg
    assert (RUN_URL in report) == any(recorded)
    for index in range(len(recorded)):
        assert f"([record](scoreboard/results/demo-{index}.json))" in report
    data = json.loads(raw)
    assert data["measured"] == single
    assert data["measurement_dates"] == sorted({d for d in recorded if d})

@pytest.mark.parametrize(("operations", "handshakes", "expected"), [
    (["sign"], {}, "unclassified public-key operations"),
    (["sign", "tls-handshake"], {"TLS-group-unknown": 1}, "unclassified public-key operations"),
    (["tls-handshake"], {}, "TLS only"),
    ([], {}, "unclassified public-key operations"),
])
def test_unknown_family_needs_handshake_evidence(operations, handshakes, expected):
    import runpy

    bucket = runpy.run_path(str(SCOREBOARD / "build.py"))["bucket"]
    record = {"status": "traced", "test_summary": "1 passed", "calls_by_family": {"unknown": 1},
              "operations": [{"operation": op} for op in operations], "tls_handshakes": handshakes}
    assert bucket(record) == expected
