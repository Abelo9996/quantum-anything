# Changelog

## 0.1.0

First release.

- `swap`: run the test command once per profile and judge crypto-agility from what ran. Verdict by code path, with `expect`, `forbid` and an allow list that requires a reason.
- `trace`: list every public-key operation a command performed, by algorithm, operation and call site.
- `scan`: text-level inventory for Python, JavaScript and TypeScript, Go, Java and Kotlin, Rust, C and C++, C#, Ruby, PHP and common config files.
- `init`: starter `quantum-anything.toml`.
- Python probe for the `cryptography` package (keys, signatures, key exchange, ML-KEM, ML-DSA, HPKE, X.509 signing) and for `ssl` handshakes.
- Agent skill in `skills/quantum-anything`.
- Two example apps: `examples/vault-before` fails the swap test, `examples/vault-after` passes it under three algorithm sets.
