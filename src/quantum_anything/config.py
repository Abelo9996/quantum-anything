"""Read quantum-anything.toml."""

from __future__ import annotations

import json
import os
import shlex
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

CONFIG_NAME = "quantum-anything.toml"


class ConfigError(Exception):
    pass


@dataclass
class Profile:
    name: str
    env: dict[str, str] = field(default_factory=dict)
    expect: list[str] = field(default_factory=list)
    forbid: list[str] = field(default_factory=list)


@dataclass
class Allow:
    site: str = "*"  # matches the line that made the call, "path:line"
    via: str = ""  # matches any app frame on the way there, "path:line" or "path::function"
    alg: str = "*"
    reason: str = ""


@dataclass
class Config:
    root: Path
    command: list[str]
    profiles: list[Profile]
    allow: list[Allow] = field(default_factory=list)


def _strings(value, where: str) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return list(value)
    raise ConfigError(f"{where} must be a string or a list of strings")


def split_command(command: str, windows: bool = os.name == "nt") -> list[str]:
    """Split a command written as one string into a program and its arguments."""
    if not windows:
        return shlex.split(command)
    # POSIX splitting eats the backslashes of a Windows path, so keep them and only strip the quotes.
    parts = shlex.split(command, posix=False)
    return [part[1:-1] if len(part) >= 2 and part[0] == part[-1] and part[0] in "\"'" else part for part in parts]


def toml_command(parts: list[str]) -> str:
    """The command as a TOML value: one string when that is unambiguous, a list otherwise."""
    if parts and all(part and not any(ch.isspace() or ch in "\"'\\" for ch in part) for part in parts):
        return json.dumps(" ".join(parts))
    return "[" + ", ".join(json.dumps(part) for part in parts) + "]"


def load(path: Path) -> Config:
    path = Path(path)
    if path.is_dir():
        path = path / CONFIG_NAME
    if not path.is_file():
        raise ConfigError(f"no {CONFIG_NAME} found at {path}. Run `quantum-anything init` to create one.")
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise ConfigError(f"{path}: {error}") from error

    command = data.get("command")
    if isinstance(command, str):
        try:
            command = split_command(command)
        except ValueError as error:
            raise ConfigError(f"`command` has invalid quoting: {error}. Use a TOML list for separate arguments.") from error
    elif command is None:
        command = []
    elif not (isinstance(command, list) and all(isinstance(part, str) for part in command)):
        raise ConfigError("`command` must be a string or a list of strings")

    raw_profiles = data.get("profiles", {})
    if not isinstance(raw_profiles, dict):
        raise ConfigError("`profiles` must be a table")
    profiles = []
    for name, body in raw_profiles.items():
        if not isinstance(body, dict):
            raise ConfigError(f"profiles.{name} must be a table")
        env = body.get("env", {})
        if not isinstance(env, dict):
            raise ConfigError(f"profiles.{name}.env must be a table")
        profiles.append(
            Profile(
                name=name,
                env={str(key): str(value) for key, value in env.items()},
                expect=_strings(body.get("expect"), f"profiles.{name}.expect"),
                forbid=_strings(body.get("forbid"), f"profiles.{name}.forbid"),
            )
        )

    allow = []
    raw_allow = data.get("allow", [])
    if not isinstance(raw_allow, list):
        raise ConfigError("`allow` must be written as [[allow]] tables")
    for index, entry in enumerate(raw_allow):
        if not isinstance(entry, dict):
            raise ConfigError(f"allow entry {index + 1} must be a table")
        reason = entry.get("reason", "")
        if not isinstance(reason, str) or not reason.strip():
            raise ConfigError(f"allow entry {index + 1} needs a nonempty string `reason`")
        reason = reason.strip()
        if "site" not in entry and "via" not in entry:
            raise ConfigError(f"allow entry {index + 1} needs a `site` or a `via`")
        allow.append(
            Allow(
                site=str(entry.get("site", "*")),
                via=str(entry.get("via", "")),
                alg=str(entry.get("alg", "*")),
                reason=reason,
            )
        )

    return Config(root=path.parent.resolve(), command=command, profiles=profiles, allow=allow)


TEMPLATE = """\
# quantum-anything.toml
#
# The swap test runs `command` once per profile and watches which public-key
# algorithms your code really uses. A profile is a set of environment variables
# that tells your app which algorithms to pick.

command = {command}

# The first profile is the baseline: what you run today.
[profiles.classical]
env = {{ APP_CRYPTO = "classical" }}

# What you are migrating to.
[profiles.hybrid]
env = {{ APP_CRYPTO = "hybrid" }}
# Patterns that must show up in this run, and patterns that must not.
# expect = ["HPKE-MLKEM768-X25519", "ML-DSA-65"]
# forbid = ["RSA-*", "ECDSA-*", "Ed25519"]

# A third set proves the switch is a real switch and not a one-time rewrite.
[profiles.high]
env = {{ APP_CRYPTO = "high" }}

# Code paths that are allowed to stay on one algorithm. A reason is required.
# `site` matches the line that makes the call. `via` matches any of your own
# frames on the way there, written as "path:line" or "path::function".
# [[allow]]
# site = "app/legacy.py:*"
# alg = "RSA-*"
# reason = "verifies documents signed before the migration"
#
# [[allow]]
# via = "tests/test_app.py::test_old_files_still_open"
# alg = "*"
# reason = "builds a file under the old algorithm on purpose"
"""
