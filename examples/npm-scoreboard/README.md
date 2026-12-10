# What three npm test suites exercised

On Node 24.22.3, the `jose` test suite exercised **39 ML-DSA operations**. The same probe saw only classical public-key operations in `jws` and no public-key operations in `dotenv-expand`. All three measurements were recorded on December 9, 2026 UTC. [Inspect the calls by ML-DSA parameter set](https://abelo9996.github.io/quantum-anything/#jose-operations).

![The jose suite exercised post-quantum algorithms and jws exercised classical algorithms. The dotenv-expand suite recorded zero public-key calls.](scoreboard.svg)

| Package revision | Upstream test result | What the probe observed |
| --- | --- | --- |
| [jose at 58bb92a](https://github.com/panva/jose/commit/58bb92ae61193d83eb6cb7dc4a538b435d9eb822) | 568 passed | 608 classical calls and 39 calls across ML-DSA-44, ML-DSA-65 and ML-DSA-87. [Record](results/jose.json) · [Actions run](https://github.com/Abelo9996/quantum-anything/actions/runs/48244004803) |
| [jws at 44e9094](https://github.com/brianloveswords/node-jws/commit/44e90947915a238c5bca6bf66d5d7d36edb656a6) | 81 passed | 19 RSA-2048 and 13 ECDSA signing or verification calls. [Record](results/jws.json) · [Actions run](https://github.com/Abelo9996/quantum-anything/actions/runs/48245408170) |
| [dotenv-expand at 2dab1f4](https://github.com/dotenvx/dotenv-expand/commit/2dab1f41d0221a72e52d804adb5bf6498d468184) | 57 passed | Its tests exercised no public-key operations visible to the probe. [Record](results/dotenv-expand.json) · [Actions run](https://github.com/Abelo9996/quantum-anything/actions/runs/48245626920) |

The headline **1 of 2** counts suites that exercised public-key operations. The zero-call control stays visible in the table. The probe observes Node's built-in crypto APIs, and the records describe only these test suites and revisions.

## Rebuild the result offline

From the root of a clean checkout, use Python 3.11 or later. Each JSON file is the unedited result artifact from its linked Actions run. Its requested_commit and commit_sha fields identify the requested and measured source revisions.

```sh
mkdir -p scoreboard/npm/results
cp examples/npm-scoreboard/results/*.json scoreboard/npm/results/
python3 scoreboard/build.py
git diff --no-index -- examples/npm-scoreboard/scoreboard.svg docs/assets/scoreboard-npm.svg
```

The comparison exits 0 for a matching tile. Open `SCOREBOARD-NPM.md` for the table and `scoreboard/npm/data.json` for the counts. Building reads every record in `scoreboard/npm/results/`.

## Make a new measurement

On an Actions-enabled fork, open **Actions → scoreboard-npm → Run workflow** and enter `jose,jws,dotenv-expand` in the package filter. Leave **revision** empty to measure the current upstream revisions. To repeat the saved `jose` measurement, enter only `jose` and set **revision** to `58bb92ae61193d83eb6cb7dc4a538b435d9eb822`. Compare the record’s `commit_sha`, Node version, test result and operation counts. Two [hosted](https://github.com/Abelo9996/quantum-anything/actions/runs/48244004803) [runs](https://github.com/Abelo9996/quantum-anything/actions/runs/48242656452) on Node 24.22.3 each recorded 14 ML-DSA signing and 14 verification calls across 568 passing tests. Download the `scoreboard-npm` artifact. [Share your package trace](https://github.com/Abelo9996/quantum-anything/issues/new?template=example-run.yml) with the tile, run URL and measured package commit.

To trace your own test suite, follow the [installation and first trace](../../README.md#install). To contribute another package, add its repository and test setup to the [npm package list](../../scoreboard/npm/packages.json) and include your run in a pull request.
