<p align="center">
  <img src="docs/assets/banner.svg" alt="quantum-anything: make any codebase quantum-safe, then prove it can switch again" width="100%">
</p>

<p align="center"><b>Make any codebase quantum-safe. Then prove it can switch again.</b></p>

<p align="center">
  <a href="https://github.com/Abelo9996/quantum-anything/actions/workflows/ci.yml"><img src="https://github.com/Abelo9996/quantum-anything/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-5eead4" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/ML--KEM%20%C2%B7%20ML--DSA%20%C2%B7%20hybrid%20HPKE-traced-a78bfa" alt="ML-KEM, ML-DSA and hybrid HPKE are traced">
  <img src="https://img.shields.io/badge/agent%20skill-included-8ab8fb" alt="Agent skill included">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-555" alt="MIT license"></a>
</p>

Moving to post-quantum cryptography once is not enough. Algorithms get weakened and standards get revised, so the next move has to be a setting, not another rewrite. That property is called crypto-agility. Everyone recommends it and almost nobody tests it.

**quantum-anything is the test.** Your coding agent does the migration. quantum-anything runs your test suite once per algorithm set, watches which public-key algorithms really execute, and names every line of code that did not change.

<p align="center"><img src="docs/assets/demo-before.svg" alt="quantum-anything swap on an app that ignores its crypto setting: NOT AGILE, with every hard-wired line listed" width="100%"></p>

After the fix, same command:

<p align="center"><img src="docs/assets/demo-after.svg" alt="quantum-anything swap on the migrated app: AGILE under three algorithm sets" width="100%"></p>

Both are real runs of the apps in [`examples/`](examples).

## Install

```sh
pip install git+https://github.com/Abelo9996/quantum-anything
```

The command is `quantum-anything`. It needs Python 3.11 or newer and has no dependencies. The probe it attaches to your tests is standard library only and runs on your project's own Python (3.8+).

## Use

```sh
quantum-anything scan .                 # where does the source mention public-key crypto
quantum-anything trace -- pytest -q     # what really runs, by call site
quantum-anything init                   # write a starter quantum-anything.toml
quantum-anything swap                   # the swap test
```

| command | what it does |
|---|---|
| `scan [path]` | text inventory across 9 languages and common config files. Fast, and wrong in both directions, like every scanner. |
| `trace -- <cmd>` | runs the command and lists the algorithms it really used, with file, line and call count. |
| `swap` | runs the command under every profile and judges agility. Exit code 0 only for `AGILE`. |
| `init` | writes a commented `quantum-anything.toml`. |

`swap` flags: `--profile NAME` (repeatable), `--strict` (also fail on post-quantum paths that never changed), `--report FILE` (Markdown for a pull request), `--json`, `--show-output`.

### quantum-anything.toml

```toml
command = "python -m pytest -q"

[profiles.classical]                 # the first profile is the baseline
env = { VAULT_CRYPTO = "classical" }

[profiles.hybrid]
env = { VAULT_CRYPTO = "hybrid" }
expect = ["HPKE-MLKEM768-X25519", "ML-DSA-65"]
forbid = ["Ed25519", "ECDSA-*"]

[profiles.high]
env = { VAULT_CRYPTO = "high" }
expect = ["HPKE-MLKEM1024-P-384", "ML-DSA-87"]

[[allow]]                            # a reason is required
site = "vault/legacy.py:*"
alg = "RSA-*"
reason = "verifies licenses issued before the migration; never signs"
```

A profile is a set of environment variables that tells your app which algorithms to use. Two profiles prove a rewrite. Three prove a switch.

## Evidence, not grep

The verdict is `AGILE` only when all four hold:

- **Your tests pass under every profile.**
- **Every profile ran what it promised** (`expect`) and nothing it ruled out (`forbid`).
- **Changing the profile changed what ran.** A setting that reaches no code fails.
- **No code path ran the same algorithms under every profile**, unless it is on the allow list with a reason.

And three things a source scanner cannot do:

- **Judged by code path, not by line.** Two callers that reach the same line are judged separately, so a product path that follows the profile cannot hide a caller that always asks for RSA.
- **The outer operation only.** A hybrid HPKE seal runs X25519 and ML-KEM inside. It is reported once, as the hybrid.
- **Your line, not the library's.** A signature made deep inside PyJWT is attributed to the line of your project that led there.

If the probe sees no public-key operations at all, that is a failure, never a pass. The probe records algorithm names and code locations. It never records keys, messages or signatures.

## Tried on real code

`quantum-anything trace` on the test suites of eight widely used Python projects, each at the commit shown, with cryptography 51.0.1 on Python 3.13:

| project | tests run | public-key calls | call sites | post-quantum calls |
|---|---|---|---|---|
| [Paramiko](https://github.com/paramiko/paramiko) `e930732` | whole suite, 553 pass | 2,743 | 33 | 749 (ML-KEM-768) |
| [jwcrypto](https://github.com/latchset/jwcrypto) `e3a89d5` | whole suite, 185 pass | 322 | 32 | 114 (ML-DSA-44, 65, 87) |
| [securesystemslib](https://github.com/secure-systems-lab/securesystemslib) `5643e08` | whole suite, 89 pass | 512 | 26 | 77 (ML-DSA-44, 65, 87) |
| [AsyncSSH](https://github.com/ronf/asyncssh) `ab30aef` | `tests/test_kex.py`, 13 pass | 349 | 21 | 22 (ML-KEM-768, 1024) |
| [py_webauthn](https://github.com/duo-labs/py_webauthn) `c9ba2b7` | whole suite, 200 pass | 33 | 9 | 6 (ML-DSA-44, 65, 87) |
| [Authlib](https://github.com/authlib/authlib) `463ff2b` | `tests/jose`, 235 pass | 1,029 | 26 | none |
| [PyJWT](https://github.com/jpadilla/pyjwt) `0d231bf` | whole suite, 473 pass | 191 | 30 | none |
| [josepy](https://github.com/certbot/josepy) `9a323ec` | whole suite, 176 pass | 138 | 8 | none |

Five of the eight already run post-quantum algorithms in their own tests. This table says what each test suite executed on the day it was measured. It is not a security rating, and PyJWT and Authlib both had post-quantum work in review at the time.

Each suite ends the same way with the probe attached as without it (josepy has 2 failing tests either way in this environment). On PyJWT the traced run took 7.3 and 9.7 seconds against 6.9 untraced (two runs each, on a busy laptop).

## What it can see today

| runtime | library | traced |
|---|---|---|
| Python 3.8+ | `cryptography` (tested with 51) | key generation and loading, sign, verify, exchange, encrypt, decrypt, ML-KEM encapsulate and decapsulate, HPKE, X.509 signing |
| Python 3.8+ | `ssl` | completed TLS handshakes. The key exchange group is reported on Python versions that expose it, otherwise as `TLS-group-unknown`. |

Anything built on `cryptography` is covered through it: PyJWT, Paramiko, AsyncSSH, Authlib, jwcrypto, josepy and others.

Not traced yet: PyNaCl, PyCryptodome, liboqs-python, code that calls OpenSSL directly (pyOpenSSL), Node.js, Go, Java. Crypto done by a separate process, such as an nginx in front of your app, is outside what a test run can show. `scan` covers those languages at the text level only.

## Limits

- It sees what your tests exercise. A code path with no test is invisible to it.
- It checks that algorithms change. It does not check that a construction is secure. Use the hybrids your crypto library ships and never build your own combiner.
- Profiles switch through environment variables only.

## Use with a coding agent

[`skills/quantum-anything/SKILL.md`](skills/quantum-anything/SKILL.md) teaches an agent the loop: trace, build one seam, migrate, run the swap test until it passes. For Claude Code:

```sh
git clone https://github.com/Abelo9996/quantum-anything
cp -r quantum-anything/skills/quantum-anything ~/.claude/skills/
```

Then ask: *"Make this project crypto-agile and prove it with quantum-anything."* The agent writes the migration. quantum-anything decides whether it worked.

## Development

```sh
uv venv --python 3.13 && uv pip install -e ".[dev]"
pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT
