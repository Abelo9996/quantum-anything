"""Command line for quantum-anything."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from . import __version__, report
from .config import CONFIG_NAME, TEMPLATE, Config, ConfigError, load, toml_command
from .scan import scan, scan_text
from .swap import run_swap
from .trace import run_traced

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_USAGE = 2


def _split_command(argv: list[str]) -> tuple[list[str], list[str]]:
    if "--" in argv:
        index = argv.index("--")
        return argv[:index], argv[index + 1 :]
    return argv, []


def _guess_command(root: Path) -> str:
    manifest = root / "package.json"
    if not manifest.is_file() or any((root / name).exists() for name in ("pyproject.toml", "setup.py", "pytest.ini")):
        return "pytest -q"
    if not (root / "tests").exists():
        return "npm test"
    # Both languages use tests/. Look for an explicit npm test command.
    try:
        package = json.loads(manifest.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return "pytest -q"
    scripts = package.get("scripts") if isinstance(package, dict) else None
    if isinstance(scripts, dict) and isinstance(scripts.get("test"), str) and scripts["test"].strip():
        return "npm test"
    return "pytest -q"


def cmd_init(args, command) -> int:
    root = Path(args.path).resolve()
    if not root.is_dir():
        print(f"quantum-anything: {root} is not a project directory. Run init from an existing checkout or pass its directory.", file=sys.stderr)
        return EXIT_USAGE
    target = root / CONFIG_NAME
    if target.exists() and not args.force:
        print(f"{target} already exists. Use --force to overwrite.", file=sys.stderr)
        return EXIT_USAGE
    chosen = toml_command(command or _guess_command(root).split())
    target.write_text(TEMPLATE.format(command=chosen), encoding="utf-8")
    print(f"Wrote {target}")
    print("Next: set the env of each profile to whatever switches algorithms in your app, then run `quantum-anything swap`.")
    return EXIT_OK


def cmd_scan(args, command) -> int:
    root = Path(args.path).resolve()
    if not root.exists():
        print(f"{root} does not exist", file=sys.stderr)
        return EXIT_USAGE
    findings = scan(root)
    if args.json:
        print(json.dumps([{"algorithm": f.alg, "family": f.family, "path": f.path, "line": f.line, "text": f.text} for f in findings], indent=2))
    else:
        print(scan_text(findings))
    return EXIT_OK


def cmd_trace(args, command) -> int:
    if not command:
        print("usage: quantum-anything trace -- <command that exercises your code, for example pytest>", file=sys.stderr)
        return EXIT_USAGE
    root = Path(args.path).resolve()
    with tempfile.TemporaryDirectory(prefix="quantum-anything-") as scratch:
        run = run_traced(command, root=root, out_dir=Path(scratch), show_output=not args.json and not args.quiet)
        if args.json:
            print(json.dumps(report.trace_json(run), indent=2))
        else:
            print()
            print(report.trace_text(run))
            if run.exit_code != 0:
                print(f"\nNote: the command exited with code {run.exit_code}.")
    if not run.events:
        return EXIT_FAIL
    return EXIT_OK


def cmd_swap(args, command) -> int:
    try:
        config: Config = load(Path(args.config))
    except ConfigError as error:
        print(f"quantum-anything: {error}", file=sys.stderr)
        return EXIT_USAGE
    if command:
        config.command = command
    if not config.command:
        print("quantum-anything: no command. Set `command` in quantum-anything.toml or pass it after `--`.", file=sys.stderr)
        return EXIT_USAGE
    if args.profile:
        wanted = list(args.profile)
        missing = [name for name in wanted if name not in {p.name for p in config.profiles}]
        if missing:
            print(f"quantum-anything: unknown profile(s): {', '.join(missing)}", file=sys.stderr)
            return EXIT_USAGE
        config.profiles = [p for p in config.profiles if p.name in wanted]
    if len(config.profiles) < 2:
        print("quantum-anything: a swap test needs at least two profiles.", file=sys.stderr)
        return EXIT_USAGE

    def announce(profile):
        if not args.json:
            print(f"running under profile `{profile.name}` ...", file=sys.stderr, flush=True)

    result = run_swap(config, strict=args.strict, show_output=args.show_output, on_start=announce)
    out_dir = config.root / ".quantum-anything"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "last.json").write_text(json.dumps(report.swap_json(result), indent=2) + "\n")
    if args.report:
        Path(args.report).write_text(report.swap_markdown(result), encoding="utf-8")
    if args.badge:
        from .badge import badge

        Path(args.badge).write_text(badge(result.agile, len(result.profiles)), encoding="utf-8")
    if args.json:
        print(json.dumps(report.swap_json(result), indent=2))
    else:
        print()
        print(report.swap_text(result))
        if args.report:
            print(f"\nReport written to {args.report}")
    return EXIT_OK if result.agile else EXIT_FAIL


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="quantum-anything",
        description="Prove your code can change its public-key algorithms, by running your tests under each set and watching what runs.",
    )
    parser.add_argument("--version", action="version", version=f"quantum-anything {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("scan", help="list where the source mentions public-key crypto")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_scan)

    p = sub.add_parser("trace", help="run a command and list the public-key algorithms it really used, by call site")
    p.add_argument("--path", default=".", help="project root (default: current directory)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--quiet", action="store_true", help="hide the command's own output")
    p.set_defaults(func=cmd_trace)

    p = sub.add_parser("swap", help="run the tests under every profile and judge whether the code is crypto-agile")
    p.add_argument("--config", default=".", help=f"path to {CONFIG_NAME} or its directory")
    p.add_argument("--profile", action="append", help="only run these profiles (repeatable)")
    p.add_argument("--strict", action="store_true", help="also fail on post-quantum call sites that never changed algorithm")
    p.add_argument("--report", metavar="FILE", help="write a Markdown report, for example SWAP-REPORT.md")
    p.add_argument("--badge", metavar="FILE", help="write an SVG badge with the verdict, for your README")
    p.add_argument("--json", action="store_true")
    p.add_argument("--show-output", action="store_true", help="show the command's own output")
    p.set_defaults(func=cmd_swap)

    p = sub.add_parser("init", help=f"write a starter {CONFIG_NAME}")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_init)
    return parser


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    own, command = _split_command(argv)
    args = build_parser().parse_args(own)
    for stream in (sys.stdout, sys.stderr):
        # A report can hold file names that a redirected Windows console cannot encode.
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    return args.func(args, command)


if __name__ == "__main__":
    raise SystemExit(main())
