"""Run the real CLI against the example apps, with the real probe attached."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("cryptography")

EXAMPLES = Path(__file__).parent.parent / "examples"


def quantum_anything(*args, cwd):
    env = dict(os.environ)
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    return subprocess.run([sys.executable, "-m", "quantum_anything", *args], cwd=cwd, env=env, capture_output=True, text=True)


def test_unmigrated_app_fails_and_names_every_hard_wired_line():
    done = quantum_anything("swap", "--json", cwd=EXAMPLES / "vault-before")
    assert done.returncode == 1, done.stderr
    data = json.loads(done.stdout)
    assert data["agile"] is False
    assert all(profile["tests_pass"] for profile in data["profiles"])
    assert data["profiles"][1]["same_as_baseline"] is True
    wired = {(item["where"].split(":")[0], item["algorithm"]) for item in data["hard_wired"]}
    assert ("vault/license.py", "RSA-2048") in wired
    assert ("vault/release.py", "Ed25519") in wired
    assert ("vault/seal.py", "HPKE-X25519") in wired


def test_migrated_app_passes_under_three_algorithm_sets(tmp_path):
    report = tmp_path / "SWAP-REPORT.md"
    done = quantum_anything("swap", "--json", "--report", str(report), cwd=EXAMPLES / "vault-after")
    assert done.returncode == 0, done.stdout + done.stderr
    data = json.loads(done.stdout)
    assert data["agile"] is True
    assert data["hard_wired"] == []
    by_name = {profile["name"]: set(profile["algorithms"]) for profile in data["profiles"]}
    assert "Ed25519" in by_name["classical"]
    assert {"HPKE-MLKEM768-X25519", "ML-DSA-65"} <= by_name["hybrid"]
    assert {"HPKE-MLKEM1024-P-384", "ML-DSA-87"} <= by_name["high"]
    assert "Ed25519" not in by_name["hybrid"]
    assert report.read_text().startswith("# Swap test: AGILE")


def test_trace_reports_call_sites_in_the_project(tmp_path):
    done = quantum_anything("trace", "--json", "--", sys.executable, "-m", "pytest", "-q", cwd=EXAMPLES / "vault-before")
    assert done.returncode == 0, done.stderr
    events = json.loads(done.stdout)["events"]
    assert {"algorithm": "RSA-2048", "operation": "sign"}.items() <= next(e for e in events if e["where"].startswith("vault/license.py") and e["operation"] == "sign").items()
    assert all(not e["where"].startswith("/") for e in events)


def test_hybrid_internals_are_not_double_counted():
    done = quantum_anything("swap", "--json", "--profile", "classical", "--profile", "hybrid", cwd=EXAMPLES / "vault-after")
    data = json.loads(done.stdout)
    hybrid = next(profile for profile in data["profiles"] if profile["name"] == "hybrid")
    seal_ops = [e for e in hybrid["events"] if e["where"].startswith("vault/seal.py") and e["operation"] in ("exchange", "encapsulate", "decapsulate")]
    assert seal_ops == []


def test_trace_with_no_crypto_is_a_failure(tmp_path):
    done = quantum_anything("trace", "--json", "--", sys.executable, "-c", "print('hi')", cwd=tmp_path)
    assert done.returncode == 1
    assert json.loads(done.stdout)["events"] == []


def test_swap_needs_two_profiles(tmp_path):
    (tmp_path / "quantum-anything.toml").write_text('command = "true"\n[profiles.only]\nenv = {}\n')
    done = quantum_anything("swap", cwd=tmp_path)
    assert done.returncode == 2
    assert "at least two profiles" in done.stderr


def test_badge_reflects_the_verdict(tmp_path):
    good = tmp_path / "good.svg"
    bad = tmp_path / "bad.svg"
    quantum_anything("swap", "--badge", str(good), cwd=EXAMPLES / "vault-after")
    quantum_anything("swap", "--badge", str(bad), cwd=EXAMPLES / "vault-before")
    assert "3 algorithm sets" in good.read_text() and "#2ea44f" in good.read_text()
    assert "not yet" in bad.read_text() and "#d73a49" in bad.read_text()
