# Scoreboard

Which widely downloaded Python packages run post-quantum algorithms in their own tests? The answer is in [`SCOREBOARD.md`](../SCOREBOARD.md).

## How packages were chosen

1. Start from the 2,500 most downloaded PyPI packages (list of 2026-12-01 from [top-pypi-packages](https://github.com/hugovk/top-pypi-packages)).
2. Keep those that declare a dependency on `cryptography`, required or optional: 106 packages.
3. Leave out type stubs, packages with no public source repository, packages buried in very large multi-package repositories, large frameworks where cryptography is a side feature, and packages whose tests need an outside service such as a database or a cloud account.

42 packages remain. They are listed in [`packages.json`](packages.json) with the settings used for each. Nothing was removed because of its result.

## How it runs

The `scoreboard` workflow gives every package its own clean Linux machine. [`run_one.py`](run_one.py) clones the project, installs it with whatever test dependencies it declares, runs its tests with the quantum-anything probe attached, and writes one JSON file. [`build.py`](build.py) turns the JSON files into the table.

Each result records its UTC run date and, on GitHub Actions, its run URL. Rebuilding the table or tile image reads those saved dates. Mixed runs show a date range, and older records without dates are identified as undated. The published JSON keeps each package’s provenance.

Setups that fail are reported as "not measured" in the table. They are never dropped.

## Run it yourself

```sh
python scoreboard/run_one.py pyjwt
python scoreboard/build.py
```

To add a package, add an entry to `packages.json` and open a pull request.
