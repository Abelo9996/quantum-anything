# What two npm test suites exercised

The Node.js probe counted **32 public-key calls at two sites** during the `jws` tests. The `dotenv-expand` tests passed with **zero observed public-key calls**. Both ran on Node 24.22.3 on December 9, 2026 UTC.

![One qualifying package, jws, exercised classical public-key operations](scoreboard.svg)

| Package revision | Upstream test result | What the probe observed |
| --- | --- | --- |
| [jws at 44e9094](https://github.com/brianloveswords/node-jws/commit/44e9094) | 81 passed | 19 RSA-2048 and 13 ECDSA signing or verification calls. [Record](results/jws.json) · [Actions run](https://github.com/Abelo9996/quantum-anything/actions/runs/48235010564) |
| [dotenv-expand at 2dab1f4](https://github.com/dotenvx/dotenv-expand/commit/2dab1f4) | 57 passed | Its tests exercised no public-key operations visible to the probe. [Record](results/dotenv-expand.json) · [Actions run](https://github.com/Abelo9996/quantum-anything/actions/runs/48233576171) |

Only `jws` enters the tile's denominator. Its tests exercised classical signing and verification. Neither test run showed a post-quantum operation. The probe observes Node's built-in crypto APIs, and the records describe only these test suites and revisions.

## Rebuild the result offline

From the root of a clean checkout, use Python 3.11 or later. The two JSON files are the saved measurements from the linked Actions runs.

```sh
mkdir -p scoreboard/npm/results
cp examples/npm-scoreboard/results/*.json scoreboard/npm/results/
python3 scoreboard/build.py
git diff --no-index -- examples/npm-scoreboard/scoreboard.svg docs/assets/scoreboard-npm.svg
```

The comparison exits 0 for a matching tile. Open `SCOREBOARD-NPM.md` for the table and `scoreboard/npm/data.json` for the counts. Building reads every record in `scoreboard/npm/results/`.

## Make a new measurement

On an Actions-enabled fork, open **Actions → scoreboard-npm → Run workflow** and enter `jws,dotenv-expand` in the package filter. The workflow tests the upstream revisions available at run time. Download the `scoreboard-npm` artifact and share its tile with the run URL and package commits.

To trace your own test suite, follow the [installation and first trace](../../README.md#install). To contribute another package, add its repository and test setup to the [npm package list](../../scoreboard/npm/packages.json) and include your run in a pull request.
