<p align="center">
  <img src="docs/assets/banner.svg" alt="quantum-anything: make any codebase quantum-safe, then prove it can switch again" width="100%">
</p>

<p align="center"><b>Make any codebase quantum-safe. Then prove it can switch again.</b></p>

<p align="center">
  <a href="https://github.com/Abelo9996/quantum-anything/actions/workflows/ci.yml"><img src="https://github.com/Abelo9996/quantum-anything/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/traces-Python%20%C2%B7%20Node.js-5eead4" alt="Traces Python and Node.js">
  <img src="https://img.shields.io/badge/ML--KEM%20%C2%B7%20ML--DSA%20%C2%B7%20hybrid%20HPKE-traced-a78bfa" alt="ML-KEM, ML-DSA and hybrid HPKE are traced">
  <img src="https://img.shields.io/badge/agent%20skill-included-8ab8fb" alt="Agent skill included">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-555" alt="MIT license"></a>
</p>

Moving to post-quantum cryptography once is not enough. Algorithms get weakened and standards get revised, so the next move has to be a setting, not another rewrite. That property is called crypto-agility. Everyone recommends it and almost nobody tests it.

**quantum-anything is the test.** Your coding agent does the migration. quantum-anything runs your test suite once per algorithm set, watches which public-key algorithms really execute, and names every line of code that did not change.

<p align="center"><img src="docs/assets/demo-before.gif" alt="quantum-anything swap on an app that ignores its crypto setting: NOT AGILE, with every hard-wired line listed" width="100%"></p>

After the fix, same command:

<p align="center"><img src="docs/assets/demo-after.gif" alt="quantum-anything swap on the migrated app: AGILE under three algorithm sets" width="100%"></p>

Both are real runs of the apps in [`examples/`](examples). There is a Node.js app too: [`examples/node-vault`](examples/node-vault) passes under classical, ML-KEM-768 with ML-DSA-65, and ML-KEM-1024 with ML-DSA-87.

## Scoreboard: 10 of 33

We pointed it at the most downloaded Python packages that use the `cryptography` library and ran each project's own tests. **10 of 33 ran a post-quantum algorithm. The other 23 ran only RSA and elliptic curves.**

<p align="center"><a href="SCOREBOARD.md"><img src="docs/assets/scoreboard.svg" alt="Tile wall: 10 of 33 widely downloaded Python packages ran a post-quantum algorithm in their own tests" width="100%"></a></p>

Full table, commits and method: [`SCOREBOARD.md`](SCOREBOARD.md). It is not a security rating: it reports what each test suite executed on the day it was measured, and many packages are waiting on a standard. Anyone can re-run it with the [`scoreboard`](.github/workflows/scoreboard.yml) workflow.

## Install

```sh
pip install git+https://github.com/Abelo9996/quantum-anything
```

The command is `quantum-anything`. It needs Python 3.11 or newer to run and has no dependencies. It traces **Python and Node.js** projects: the probes it attaches to your tests use only the standard library of each and run on your project's own Python (3.8+) or Node.js.

## Use

```sh
quantum-anything scan .                 # where does the source mention public-key crypto
quantum-anything trace -- pytest -q     # what really runs, by call site
quantum-anything trace -- npm test      # same for a Node.js project
quantum-anything init                   # write a starter quantum-anything.toml
quantum-anything swap                   # the swap test
```

| command | what it does |
|---|---|
| `scan [path]` | text inventory across 9 languages and common config files. Fast, and wrong in both directions, like every scanner. |
| `trace -- <cmd>` | runs the command and lists the algorithms it really used, with file, line and call count. |
| `swap` | runs the command under every profile and judges agility. Exit code 0 only for `AGILE`. |
| `init` | writes a commented `quantum-anything.toml`. |

`swap` flags: `--profile NAME` (repeatable), `--strict` (also fail on post-quantum paths that never changed), `--report FILE` (Markdown for a pull request), `--badge FILE` (an SVG badge for your README), `--json`, `--show-output`.

### In CI, in three lines

```yaml
- uses: Abelo9996/quantum-anything@v0
  with:
    strict: "true"
```

Put it after the steps that set up Python and install your project. The build fails when the code is not crypto-agile, and the report lands in the job summary. Add `badge: crypto-agile.svg` to get a badge you can commit or publish: ![crypto-agile: 3 algorithm sets](docs/assets/badge-example.svg)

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

Every row of the [scoreboard](SCOREBOARD.md) is a real project's test suite run with the probe attached: 42 projects, among them google-auth, PyJWT, Paramiko, Twisted, Authlib, pyOpenSSL and sigstore. The largest are apprise (5,083 tests), firebase-admin (4,141) and social-auth-core (2,766). All 42 installed and produced a trace on the first automated attempt. Three are listed as not measured because their tests did not run cleanly in the automated setup.

On PyJWT the traced run took 7.3 and 9.7 seconds against 6.9 untraced (two runs each, on a busy laptop).

## What it can see today

| runtime | library | traced |
|---|---|---|
| Python 3.8+ | `cryptography` (tested with 51) | key generation and loading, sign, verify, exchange, encrypt, decrypt, ML-KEM encapsulate and decapsulate, HPKE, X.509 signing |
| Python 3.8+ | `ssl` | completed TLS handshakes. On Python 3.15 and newer the negotiated key exchange group is reported (checked on 3.15.0rc1: `TLS-X25519MLKEM768`). Older versions do not expose it, so it shows as `TLS-group-unknown`. |
| Python 3.8+ | PyNaCl | boxes and sealed boxes (X25519), signing and verifying (Ed25519) |
| Node.js | `node:crypto` | key generation and loading, one-shot and streaming sign and verify, `diffieHellman`, ECDH and DH objects, RSA encrypt and decrypt, ML-KEM `encapsulate` and `decapsulate`, ML-DSA and SLH-DSA |
| Node.js | WebCrypto (`crypto.subtle`) | `generateKey`, `importKey`, `sign`, `verify`, `deriveBits`, `deriveKey`, RSA `encrypt` and `decrypt` |
| Node.js | `node:tls` | client handshakes, with the negotiated key exchange group. A connection to a server that offers it shows up as `TLS-X25519MLKEM768`. |

Anything built on these is covered through them: PyJWT, Paramiko, AsyncSSH, Authlib and jwcrypto on the Python side, and on the Node.js side packages such as jsonwebtoken and jose, which call `node:crypto` or WebCrypto underneath. Both CommonJS and ES modules work.

On the test suite of [jsonwebtoken](https://github.com/auth0/node-jsonwebtoken) (commit `b924272`, 511 tests passing, Node.js 26) the Node.js probe saw 157 public-key calls at 14 call sites, all RSA and elliptic curves. Calls made deep inside its `jwa` dependency are reported at jsonwebtoken's own `sign.js` and `verify.js`.

Not traced yet: PyCryptodome, liboqs-python, code that calls OpenSSL directly (pyOpenSSL), pure-JavaScript crypto libraries such as noble and node-forge, Go, Java. Crypto done by a separate process, such as an nginx in front of your app, is outside what a test run can show. `scan` covers those languages at the text level only.

## Limits

- It sees what your tests exercise. A code path with no test is invisible to it.
- It checks that algorithms change. It does not check that a construction is secure. Use the hybrids your crypto library ships and never build your own combiner.
- Profiles switch through environment variables only.
- Node.js TLS servers are not traced yet, only clients.
- Post-quantum keys in `node:crypto` need a recent Node.js. Node.js 22.20 refuses `ml-kem-768`, so the `node-vault` example fails its `pq` profile there. It passes on Node.js 26.
- Tested on Linux, macOS and Windows.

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
