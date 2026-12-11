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


def test_command_string_is_split_for_the_platform():
    from quantum_anything.config import split_command

    assert split_command("pytest -q 'tests/my suite'", windows=False) == ["pytest", "-q", "tests/my suite"]
    # Windows paths keep their backslashes, quoted or not.
    assert split_command(r"C:\Python313\python.exe -m pytest", windows=True) == [r"C:\Python313\python.exe", "-m", "pytest"]
    assert split_command(r'"C:\Program Files\nodejs\npm.cmd" test', windows=True) == [r"C:\Program Files\nodejs\npm.cmd", "test"]


def test_init_writes_a_command_that_loads_back_unchanged(tmp_path):
    from quantum_anything.cli import main
    from quantum_anything.config import load

    command = [r"C:\Program Files\Python313\python.exe", "-m", "pytest", "-k", 'not "slow"']
    assert main(["init", str(tmp_path), "--", *command]) == 0
    assert load(tmp_path).command == command
    assert main(["init", str(tmp_path), "--force", "--", "pytest", "-q"]) == 0
    assert 'command = "pytest -q"' in (tmp_path / "quantum-anything.toml").read_text(encoding="utf-8")


@pytest.mark.parametrize(("manifest", "python_config", "expected"), [
    ('{"scripts":{"test":"node --test"}}', None, ["npm", "test"]),
    ('{"scripts":{"test":"node --test"}}', "pyproject.toml", ["pytest", "-q"]),
    ('{}', None, ["pytest", "-q"]),
    ('{', None, ["pytest", "-q"]),
])
def test_init_selects_test_runner_with_a_tests_directory(tmp_path, manifest, python_config, expected):
    from quantum_anything.cli import main

    (tmp_path / "tests").mkdir()
    (tmp_path / "package.json").write_text(manifest, encoding="utf-8")
    if python_config:
        (tmp_path / python_config).touch()
    assert main(["init", str(tmp_path)]) == 0
    assert load(tmp_path).command == expected


def test_a_cmd_launcher_is_resolved_on_windows(monkeypatch):
    import types

    from quantum_anything import trace

    assert trace._launchable(["npm", "test"]) == ["npm", "test"] or trace.os.name == "nt"
    monkeypatch.setattr(trace, "os", types.SimpleNamespace(name="nt"))
    monkeypatch.setattr(trace.shutil, "which", lambda name: r"C:\Program Files\nodejs\npm.CMD" if name == "npm" else None)
    assert trace._launchable(["npm", "test"]) == [r"C:\Program Files\nodejs\npm.CMD", "test"]
    assert trace._launchable(["missing-tool", "x"]) == ["missing-tool", "x"]



def test_init_rejects_a_missing_directory_or_file_with_a_fix(tmp_path, capsys):
    from quantum_anything.cli import main

    manifest = tmp_path / "package.json"
    manifest.write_text("{}")
    for invalid in [tmp_path / "missing", manifest]:
        assert main(["init", str(invalid)]) == 2
        error = capsys.readouterr().err
        assert "existing checkout" in error
        assert "Traceback" not in error
    assert not (tmp_path / "quantum-anything.toml").exists()


def test_swap_explains_invalid_command_quoting(tmp_path, capsys):
    from quantum_anything.cli import main

    (tmp_path / "quantum-anything.toml").write_text('command = \'python "unterminated\'\n')
    assert main(["swap", "--config", str(tmp_path)]) == 2
    error = capsys.readouterr().err
    assert "`command` has invalid quoting" in error
    assert "TOML list" in error


@pytest.mark.parametrize(("content", "message"), [
    ("profiles = false", "`profiles` must be a table"),
    ("[profiles.default]\nenv = []", "profiles.default.env must be a table"),
    ("allow = {}", "`allow` must be written as"),
])
def test_explicit_wrong_container_types_are_rejected(tmp_path, content, message):
    (tmp_path / "quantum-anything.toml").write_text(content, encoding="utf-8")
    with pytest.raises(ConfigError) as failure:
        load(tmp_path)
    assert message in str(failure.value)


def test_allow_reason_must_be_a_nonempty_string(tmp_path):
    config = tmp_path / "quantum-anything.toml"
    for value in ('true', '["migration review"]', '"   "'):
        config.write_text(f'[[allow]]\nsite = "x.py:*"\nreason = {value}\n', encoding="utf-8")
        with pytest.raises(ConfigError, match="nonempty string"):
            load(tmp_path)
