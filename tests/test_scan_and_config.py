from pathlib import Path

import pytest

from quantum_anything.config import ConfigError, load
from quantum_anything.scan import scan


def test_scan_finds_classical_and_post_quantum(tmp_path):
    (tmp_path / "a.py").write_text("key = rsa.generate_private_key(65537, 2048)\n")
    (tmp_path / "b.js").write_text("crypto.generateKeyPairSync('ec', { namedCurve: 'P-256' })\n")
    (tmp_path / "c.go").write_text("priv, _ := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)\n")
    (tmp_path / "d.rs").write_text("let kem = MlKem768::generate();\n")
    (tmp_path / "quantum-anything.toml").write_text('expect = ["ML-DSA-65"]\n')
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "x.js").write_text("createECDH('secp256k1')\n")
    found = {(f.path, f.alg) for f in scan(tmp_path)}
    assert ("a.py", "RSA") in found
    assert ("b.js", "ECC") in found
    assert ("c.go", "ECC") in found
    assert ("d.rs", "ML-KEM") in found
    assert not any(path.startswith("node_modules") or path == "quantum-anything.toml" for path, _ in found)


def test_scan_never_prints_key_material(tmp_path):
    (tmp_path / "id.pem").write_text("-----BEGIN RSA PRIVATE KEY-----\nMIIsecret\n-----END RSA PRIVATE KEY-----\n")
    (found,) = scan(tmp_path)
    assert found.alg == "private key file"
    assert "MII" not in found.text and "BEGIN" not in found.text


def test_allow_requires_a_reason(tmp_path):
    (tmp_path / "quantum-anything.toml").write_text('command = "pytest"\n[profiles.a]\n[profiles.b]\n[[allow]]\nsite = "x.py:*"\n')
    with pytest.raises(ConfigError, match="reason"):
        load(tmp_path)


def test_load_reads_profiles_in_order(tmp_path):
    (tmp_path / "quantum-anything.toml").write_text(
        'command = "pytest -q"\n[profiles.classical]\nenv = { A = "1" }\n[profiles.hybrid]\nenv = { A = "2" }\nexpect = "ML-KEM-*"\n'
    )
    config = load(tmp_path)
    assert config.command == ["pytest", "-q"]
    assert [p.name for p in config.profiles] == ["classical", "hybrid"]
    assert config.profiles[1].expect == ["ML-KEM-*"]
    assert config.root == Path(tmp_path).resolve()
