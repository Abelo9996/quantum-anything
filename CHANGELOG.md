# Changelog

## 0.3.2

Found by running on a Windows machine:

- `npm test` and other `.cmd` launchers (npx, yarn, pnpm) can be started on Windows. They used to fail with "command not found", including the command `init` suggests for a Node.js project.
- A command written as one string keeps the backslashes of a Windows path, and `init` writes a command that loads back unchanged.
- Config, trace and report files are read and written as UTF-8 on every platform.
- The package manager itself is no longer traced. `npm test` could report npm's own network handshake as an algorithm of your project.
- A failed profile says why: the first error from its output and where the full output is.
- The test suite now also runs on Windows. The scoreboard was re-run with the 0.3.1 probe and is unchanged at 10 of 33.

## 0.3.1

- PyNaCl is traced: boxes and sealed boxes (X25519), signing and verifying (Ed25519).
- Confirmed on Python 3.15 that TLS handshakes report their key exchange group.

Fixes from an independent review, each with a regression test:

- A profile is now compared with every earlier profile. A third profile that repeated the second used to pass.
- The Node.js probe reports an operation only after the call returned. A call that threw (an unsupported algorithm, for example) used to be counted.
- Node.js TLS handshakes on named curves such as `prime256v1` are classed as quantum-vulnerable instead of unknown.
- The Python probe no longer breaks HPKE calls that pass their arguments by keyword.
- Node.js call sites in paths that contain parentheses are attributed correctly.
- Call counts survive forked children, workers and killed processes.
- DH and DSA key generation in Python, WebCrypto key wrapping and X.509 certificate verification in Node.js are traced.
- A project's own `NODE_OPTIONS`, a stubbed `fs` or a replaced `Error.prepareStackTrace` no longer blind the Node.js probe.
- Clearer errors for a command that cannot start and for a malformed `allow` entry. The scan no longer flags every use of the word `Groups`.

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
