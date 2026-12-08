# Contributing

Bug reports and pull requests are welcome.

```sh
uv venv --python 3.13
uv pip install -e ".[dev]"
uv run --no-sync python -m pytest
```

A few rules keep the tool honest:

- **A probe never records data.** Algorithm names, operation names, file names and line numbers only. No keys, messages, signatures or secrets, not even hashed.
- **No silent pass.** If the tool cannot judge, it must fail and say why.
- **Every new adapter comes with a test that runs the real library**, not a mock of it.
- **Numbers in the README are measured.** If you change output shown in the README, regenerate it:

```sh
python scripts/render_gif.py docs/assets/demo-before.txt docs/assets/demo-before.gif --title "examples/vault-before"   # needs Pillow
```

Most wanted: probes for Go and Java, adapters for PyCryptodome and liboqs-python, and Node.js TLS servers.
