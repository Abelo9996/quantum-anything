# Changelog

## 0.3.1

- PyNaCl is traced: boxes and sealed boxes (X25519), signing and verifying (Ed25519).
- Confirmed on Python 3.15 that TLS handshakes report their key exchange group.

## 0.3.0

- Node.js support. A probe for `node:crypto`, WebCrypto and TLS clients, loaded through `NODE_OPTIONS`. Works with CommonJS and ES modules, and reports the negotiated TLS key exchange group.
- New example `examples/node-vault`: a Node.js app that passes the swap test under three algorithm sets.

## 0.2.0

- Scoreboard: the test suites of 42 widely downloaded Python packages, traced on clean machines. 10 of 33 ran a post-quantum algorithm. See `SCOREBOARD.md` and the `scoreboard` workflow.
- GitHub Action: `uses: Abelo9996/quantum-anything@v0` runs the swap test and writes the report to the job summary.
- `swap --badge FILE` writes an SVG badge with the verdict.

## 0.1.0

First release.

- `swap`: run the test command once per profile and judge crypto-agility from what ran. Verdict by code path, with `expect`, `forbid` and an allow list that requires a reason.
- `trace`: list every public-key operation a command performed, by algorithm, operation and call site.
- `scan`: text-level inventory for Python, JavaScript and TypeScript, Go, Java and Kotlin, Rust, C and C++, C#, Ruby, PHP and common config files.
- `init`: starter `quantum-anything.toml`.
- Python probe for the `cryptography` package (keys, signatures, key exchange, ML-KEM, ML-DSA, HPKE, X.509 signing) and for `ssl` handshakes.
- Agent skill in `skills/quantum-anything`.
- Two example apps: `examples/vault-before` fails the swap test, `examples/vault-after` passes it under three algorithm sets.
