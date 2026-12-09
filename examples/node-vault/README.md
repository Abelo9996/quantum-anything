# Run the Node.js vault swap test

![Node.js vault passed under three algorithm profiles](verdict.svg)

The vault seals a note, opens it, and signs and verifies a release. A compatibility test also opens a note sealed with the old algorithm. The swap test runs that suite three times and records the algorithms each profile actually used.

With Node.js 24.13.0 or 26.12.1 and the [quantum-anything CLI](../../README.md#install) installed, run this from the repository root:

```sh
cd examples/node-vault
quantum-anything swap --strict --report report.md --badge result.svg
```

The example uses Node’s built-in test runner and crypto library. Open `report.md` for the profile results and the compatibility exception. Use `result.svg` to share the verdict from your run.

| Profile | New notes | Release signatures |
| --- | --- | --- |
| classical | X25519 | Ed25519 |
| pq | ML-KEM-768 | ML-DSA-65 |
| high | ML-KEM-1024 | ML-DSA-87 |

On both tested Node.js versions, all three profiles passed and 14 code paths changed algorithm. The generated verdict badges were identical. The [profile configuration](quantum-anything.toml) allows X25519 in the compatibility test. To compare a run on another machine, include the commit, Node version and verdict in the [example run form](https://github.com/Abelo9996/quantum-anything/issues/new?template=example-run.yml).
