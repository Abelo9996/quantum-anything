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


def _node_with_ml_kem() -> bool:
    import shutil

    node = shutil.which("node")
    if not node:
        return False
    check = subprocess.run([node, "-e", "require('crypto').generateKeyPairSync('ml-kem-768')"], capture_output=True)
    return check.returncode == 0


needs_node = pytest.mark.skipif(not _node_with_ml_kem(), reason="needs a Node.js with ML-KEM (24.7 or newer)")


@needs_node
def test_node_app_passes_under_three_algorithm_sets():
    done = quantum_anything("swap", "--json", cwd=EXAMPLES / "node-vault")
    assert done.returncode == 0, done.stdout + done.stderr
    data = json.loads(done.stdout)
    assert data["agile"] is True
    by_name = {profile["name"]: set(profile["algorithms"]) for profile in data["profiles"]}
    assert "Ed25519" in by_name["classical"]
    assert {"ML-KEM-768", "ML-DSA-65"} <= by_name["pq"]
    assert {"ML-KEM-1024", "ML-DSA-87"} <= by_name["high"]
    assert all(event["runtime"] == "node" for profile in data["profiles"] for event in profile["events"])
    assert all(not event["where"].startswith("/") for profile in data["profiles"] for event in profile["events"])


@needs_node
def test_node_probe_survives_promisify_and_names_webcrypto(tmp_path):
    (tmp_path / "app.mjs").write_text(
        "import crypto from 'node:crypto';\n"
        "import { promisify } from 'node:util';\n"
        "const pair = await promisify(crypto.generateKeyPair)('ed25519');\n"
        "crypto.sign(null, Buffer.from('m'), pair.privateKey);\n"
        "const k = await crypto.subtle.generateKey({ name: 'ECDSA', namedCurve: 'P-256' }, true, ['sign']);\n"
        "await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, k.privateKey, new Uint8Array(3));\n"
        "await crypto.subtle.digest('SHA-256', new Uint8Array(3));\n"
    )
    done = quantum_anything("trace", "--json", "--", "node", "app.mjs", cwd=tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
    seen = {(e["algorithm"], e["operation"], e["where"]) for e in json.loads(done.stdout)["events"]}
    assert ("Ed25519", "keygen", "app.mjs:3") in seen
    assert ("Ed25519", "sign", "app.mjs:4") in seen
    assert ("ECDSA-P-256", "sign", "app.mjs:6") in seen
    assert not any("SHA" in alg for alg, _, _ in seen)


def test_pynacl_boxes_and_signatures_are_traced(tmp_path):
    pytest.importorskip("nacl")
    (tmp_path / "app.py").write_text(
        "from nacl.public import Box, PrivateKey, SealedBox\n"
        "from nacl.signing import SigningKey\n"
        "a, b = PrivateKey.generate(), PrivateKey.generate()\n"
        "box = Box(a, b.public_key)\n"
        "assert Box(b, a.public_key).decrypt(box.encrypt(b'hi')) == b'hi'\n"
        "sealed = SealedBox(b.public_key).encrypt(b'note')\n"
        "assert SealedBox(b).decrypt(sealed) == b'note'\n"
        "key = SigningKey.generate()\n"
        "key.verify_key.verify(key.sign(b'm'))\n"
    )
    done = quantum_anything("trace", "--json", "--", sys.executable, "app.py", cwd=tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
    seen = {(e["algorithm"], e["operation"], e["where"], e["library"]) for e in json.loads(done.stdout)["events"]}
    assert ("X25519", "keygen", "app.py:3", "pynacl") in seen
    assert ("X25519", "exchange", "app.py:4", "pynacl") in seen
    assert ("X25519", "encrypt", "app.py:6", "pynacl") in seen
    assert ("X25519", "decrypt", "app.py:7", "pynacl") in seen
    assert ("Ed25519", "sign", "app.py:9", "pynacl") in seen
    assert ("Ed25519", "verify", "app.py:9", "pynacl") in seen


def test_hpke_called_with_keyword_arguments_still_works_when_traced(tmp_path):
    (tmp_path / "app.py").write_text(
        "from cryptography.hazmat.primitives import hpke\n"
        "from cryptography.hazmat.primitives.asymmetric import x25519\n"
        "key = x25519.X25519PrivateKey.generate()\n"
        "suite = hpke.Suite(hpke.KEM.X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.AES_128_GCM)\n"
        "blob = suite.encrypt(plaintext=b'pt', public_key=key.public_key())\n"
        "assert suite.decrypt(ciphertext=blob, private_key=key) == b'pt'\n"
    )
    done = quantum_anything("trace", "--json", "--", sys.executable, "app.py", cwd=tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
    seen = {(e["algorithm"], e["operation"]) for e in json.loads(done.stdout)["events"]}
    assert ("HPKE-X25519", "encrypt") in seen and ("HPKE-X25519", "decrypt") in seen


@needs_node
def test_node_calls_that_throw_are_not_reported(tmp_path):
    (tmp_path / "app.js").write_text(
        "const crypto = require('crypto');\n"
        "try { crypto.generateKeyPairSync('ml-dsa-99'); }\n"
        "catch (e) { crypto.generateKeyPairSync('rsa', { modulusLength: 2048 }); }\n"
    )
    done = quantum_anything("trace", "--json", "--", "node", "app.js", cwd=tmp_path)
    algs = {e["algorithm"] for e in json.loads(done.stdout)["events"]}
    assert algs == {"RSA-2048"}


@needs_node
def test_node_call_sites_in_paths_with_parentheses(tmp_path):
    folder = tmp_path / "app" / "(auth)"
    folder.mkdir(parents=True)
    (folder / "login.js").write_text("const crypto = require('crypto');\nmodule.exports = () => crypto.generateKeyPairSync('ed25519');\n")
    (tmp_path / "main.js").write_text("require('./app/(auth)/login.js')();\n")
    done = quantum_anything("trace", "--json", "--", "node", "main.js", cwd=tmp_path)
    (event,) = json.loads(done.stdout)["events"]
    assert event["where"] == "app/(auth)/login.js:2"


@pytest.mark.skipif(not __import__("shutil").which("node"), reason="needs Node.js")
def test_the_package_manager_itself_is_not_traced(tmp_path):
    # Stands in for `npm test`: npm is a Node.js program that makes calls of its own and then starts the script.
    cli = tmp_path / "node_modules" / "npm" / "bin"
    cli.mkdir(parents=True)
    (cli / "npm-cli.js").write_text(
        "require('crypto').generateKeyPairSync('ed25519');\n"
        "const done = require('child_process').spawnSync(process.execPath, ['app.js'], { stdio: 'inherit' });\n"
        "process.exit(done.status);\n"
    )
    (tmp_path / "app.js").write_text("require('crypto').generateKeyPairSync('x25519');\n")
    done = quantum_anything("trace", "--json", "--", "node", "node_modules/npm/bin/npm-cli.js", cwd=tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
    assert [(event["algorithm"], event["where"].split(":")[0]) for event in json.loads(done.stdout)["events"]] == [("X25519", "app.js")]


@pytest.mark.skipif(os.name == "nt" or not __import__("shutil").which("node"), reason="needs Node.js and a POSIX shell")
def test_node_is_traced_when_the_test_script_sets_node_options_itself(tmp_path):
    # jose, oauth4webapi and every `NODE_OPTIONS=--experimental-vm-modules jest` setup do this.
    (tmp_path / "app.js").write_text("require('crypto').generateKeyPairSync('x25519');\n")
    done = quantum_anything("trace", "--json", "--", "sh", "-c", "export NODE_OPTIONS=--enable-source-maps && node app.js", cwd=tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
    assert [event["algorithm"] for event in json.loads(done.stdout)["events"]] == ["X25519"]


@pytest.mark.skipif(os.name == "nt" or not __import__("shutil").which("node"), reason="needs Node.js and a POSIX shell")
def test_node_children_are_traced_when_the_script_replaced_node_options(tmp_path):
    # jose does this: a shell script replaces NODE_OPTIONS, then a runner starts the tests with process.execPath.
    (tmp_path / "runner.js").write_text("const done = require('child_process').spawnSync(process.execPath, ['app.js'], { stdio: 'inherit' });\nprocess.exit(done.status);\n")
    (tmp_path / "app.js").write_text("require('crypto').generateKeyPairSync('x25519');\n")
    done = quantum_anything("trace", "--json", "--", "sh", "-c", "export NODE_OPTIONS=--enable-source-maps && node runner.js", cwd=tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
    assert [(event["algorithm"], event["where"].split(":")[0]) for event in json.loads(done.stdout)["events"]] == [("X25519", "app.js")]
