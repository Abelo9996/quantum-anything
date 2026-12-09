<p align="center">
  <a href="https://abelo9996.github.io/quantum-anything/"><img src="docs/assets/banner.svg" alt="Quantum Anything. Explore the same vault under three crypto profiles." width="100%"></a>
</p>

# quantum-anything

Run your tests under several public-key algorithm profiles and see which algorithms actually execute. The included vault passes its tests before and after migration. Only the migrated version changes its signing and encryption algorithms when the profile changes.

**[Explore the trace in your browser →](https://abelo9996.github.io/quantum-anything/)** · [Python package scoreboard](SCOREBOARD.md) · [Rebuild the two-package npm example](examples/npm-scoreboard/) · [Share an example run](https://github.com/Abelo9996/quantum-anything/issues/new?template=example-run.yml)

[![CI](https://github.com/Abelo9996/quantum-anything/actions/workflows/ci.yml/badge.svg)](https://github.com/Abelo9996/quantum-anything/actions/workflows/ci.yml)

## Try the vault

From an activated Python 3.11+ virtual environment:

```sh
git clone https://github.com/Abelo9996/quantum-anything.git
cd quantum-anything
python -m pip install ".[dev]"
cd examples/vault-after
quantum-anything swap
```

The final line in the [recorded run](docs/assets/demo-after.txt) is `AGILE: tests pass under 3 algorithm sets and 16 code path(s) changed algorithm.` Run the same command in [vault-before](examples/vault-before) to see which nine paths stayed fixed. [Run the Node.js vault and generate a result badge](examples/node-vault)

The [signer comparison](https://abelo9996.github.io/quantum-anything/#signer-source) shows the Python lines that replaced a fixed Ed25519 key with the algorithm chosen by the active profile.

<details>
<summary>Watch the two terminal recordings</summary>

**Before migration**

![Recorded vault run before migration](docs/assets/demo-before.gif)

**After migration**

![Recorded vault run after migration](docs/assets/demo-after.gif)

</details>

## Scoreboard: 10 of 33

We pointed it at the most downloaded Python packages that use the `cryptography` library and ran each project's own tests. **10 of 33 ran a post-quantum algorithm. In the other 23, the probe observed classical public-key operations and no identified post-quantum calls.** For example, the [pyOpenSSL trace](scoreboard/results/pyopenssl.json) includes four DSA-2048 key loads.

<p align="center"><a href="SCOREBOARD.md"><img src="docs/assets/scoreboard.svg" alt="Tile wall: 10 of 33 widely downloaded Python packages ran a post-quantum algorithm in their own tests" width="100%"></a></p>

[Read the full table and method](SCOREBOARD.md) or [rebuild the table and tile image offline](scoreboard/README.md#rebuild-the-saved-results). It is not a security rating: it reports what each test suite executed on the day it was measured, and many packages are waiting on a standard. Anyone can re-run it with the [`scoreboard`](.github/workflows/scoreboard.yml) workflow.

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
| `init` | writes a commented `quantum-anything.toml` and detects the test runner. In a mixed-language repo, choose the command with `quantum-anything init -- npm test`. |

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
- Post-quantum keys in `node:crypto` need a recent Node.js. Node.js 22.20 refuses `ml-kem-768`, so the `node-vault` example fails its `pq` profile there. The [vault example](examples/node-vault) passes on Node.js 24.13.0 and 26.12.1.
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
uv venv --python 3.13
uv pip install -e ".[dev]"
uv run --no-sync python -m pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT
