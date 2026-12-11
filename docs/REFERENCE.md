# Cryptography test reference

[Back to the README](../README.md)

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

Put it after the steps that set up Python and install your project. The build fails when the code is not crypto-agile, and the report lands in the job summary. Add `badge: crypto-agile.svg` to get a badge you can commit or publish: ![crypto-agile: 3 algorithm sets](../docs/assets/badge-example.svg)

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
