#!/usr/bin/env python3
"""Update SolidCraft design JSON files to the format the installed CLI writes.

SolidCraft keeps a design as plain-text JSON tagged with the version of the
format it was written in, for example ``"format": "solidcraft/81"``, and a
design from an older build may also list migrations in ``format_pending``.
Opening such a design and saving it again rewrites it in the current format;
the CLI writes nothing when a feature fails to rebuild, so a failed update
leaves the design exactly as it was.

The CLI is the globally installed ``solidcraft`` tool.  Set ``SOLIDCRAFT_CLI``
to use another binary, such as one from a project environment.

Usage::

    python scripts/update_solidcraft.py                 # update every design
    python scripts/update_solidcraft.py --check         # report, exit 1 if stale
    python scripts/update_solidcraft.py --dry-run       # list what would change
    python scripts/update_solidcraft.py model           # only the paths given
"""

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent

# Where the design files live, relative to the repository root.
DEFAULT_TARGETS = ("model", "bike-speedometer/enclosure")
# Folders holding generated output, which never contains a design to update.
SKIP_DIRS = {"output", "node_modules", "__pycache__"}

FORMAT_KEY = "format"
FORMAT_PREFIX = "solidcraft/"


def find_cli():
    """Return the SolidCraft CLI to drive: ``SOLIDCRAFT_CLI`` or the global tool."""
    override = os.environ.get("SOLIDCRAFT_CLI")
    if override:
        return override
    for name in ("solidcraft", "solidcraft-cli"):
        found = shutil.which(name)
        if found:
            return found
    raise SystemExit(
        "solidcraft CLI not found: install it, or set SOLIDCRAFT_CLI to its path"
    )


def read_design(path):
    """Return the JSON object in ``path``, or None when it is not readable JSON."""
    try:
        with path.open(encoding="utf-8") as handle:
            design = json.load(handle)
    except (OSError, ValueError):
        return None
    return design if isinstance(design, dict) else None


def format_version(design):
    """Return the ``solidcraft/<N>`` version of ``design``, or None without one."""
    value = design.get(FORMAT_KEY) if design else None
    if not isinstance(value, str) or not value.startswith(FORMAT_PREFIX):
        return None
    try:
        return int(value[len(FORMAT_PREFIX) :])
    except ValueError:
        return None


def walk_designs(target):
    """Yield every ``*.json`` file under ``target``, skipping generated folders."""
    for root, dirs, files in os.walk(target):
        dirs[:] = sorted(
            name
            for name in dirs
            if name.lower() not in SKIP_DIRS and not name.startswith(".")
        )
        for name in sorted(files):
            if name.lower().endswith(".json"):
                yield pathlib.Path(root) / name


def iter_designs(targets):
    """Yield ``(path, design)`` for each design file in ``targets``, without repeats."""
    seen = set()
    for target in targets:
        if target.is_file():
            candidates = [target]
        elif target.is_dir():
            candidates = walk_designs(target)
        else:
            raise SystemExit(f"not found: {target}")
        for path in candidates:
            resolved = path.resolve()
            if resolved in seen:
                continue
            design = read_design(path)
            if format_version(design) is None:
                continue
            seen.add(resolved)
            yield path, design


def display_path(path):
    """Return ``path`` relative to the repository root when it is inside it."""
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(path)


def current_format(cli):
    """Return the design format version the installed CLI writes."""
    with tempfile.TemporaryDirectory(prefix="solidcraft-format-") as tmp:
        probe = pathlib.Path(tmp) / "probe.json"
        result = subprocess.run(
            [cli, "exec", "--save", str(probe), "file.new"],
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            raise SystemExit(f"could not ask {cli} which format it writes:\n{detail}")
        version = format_version(read_design(probe))
        if version is None:
            raise SystemExit(f"{cli} wrote a design with no readable {FORMAT_KEY}")
        return version


def update(cli, path):
    """Re-save one design in place, returning an error message or None."""
    result = subprocess.run(
        [cli, "run", "--in", str(path), "--save", str(path), "--quiet"],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        return detail or f"{cli} exited with {result.returncode}"
    ensure_final_newline(path)
    return None


def ensure_final_newline(path):
    """Keep the file ending in a newline, which the CLI's writer leaves out."""
    data = path.read_bytes()
    if data and not data.endswith(b"\n"):
        path.write_bytes(data + b"\n")


def classify(design, version):
    """Return ``stale``, ``current`` or ``newer`` for a design at ``version``."""
    file_version = format_version(design)
    pending = design.get("format_pending") or []
    if file_version > version:
        return "newer"
    if file_version < version or pending:
        return "stale"
    return "current"


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Update SolidCraft design JSON files to the current format.",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help=(
            "design files or folders to update (default: model and "
            "bike-speedometer/enclosure)"
        ),
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="report designs that are not current and exit 1, writing nothing",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="list the designs that would be updated, writing nothing",
    )
    args = parser.parse_args(argv)

    cli = find_cli()
    version = current_format(cli)
    targets = [pathlib.Path(p) for p in args.paths] or [
        REPO_ROOT / target for target in DEFAULT_TARGETS
    ]

    total = 0
    stale = []
    newer = []
    for path, design in iter_designs(targets):
        total += 1
        state = classify(design, version)
        if state == "stale":
            stale.append((path, design))
        elif state == "newer":
            newer.append((path, design))

    if args.check or args.dry_run:
        for path, design in stale:
            pending = design.get("format_pending") or []
            detail = f"solidcraft/{format_version(design)} -> solidcraft/{version}"
            if pending:
                detail += f", pending: {', '.join(pending)}"
            print(f"stale   {display_path(path)}  ({detail})")
        for path, design in newer:
            print(
                f"newer   {display_path(path)}  (solidcraft/"
                f"{format_version(design)} is newer than this CLI's solidcraft/{version})"
            )
        if stale or newer:
            current = total - len(stale) - len(newer)
            print(
                f"\n{len(stale)} of {total} design(s) need updating"
                f" ({current} current, {len(newer)} newer)."
            )
            return 1
        print(f"\nAll {total} design(s) are at solidcraft/{version}.")
        return 0

    failures = []
    updated = 0
    for path, design in stale:
        label = display_path(path)
        before = format_version(design)
        error = update(cli, path)
        if error:
            failures.append((label, error))
            continue
        written = format_version(read_design(path))
        if written != version:
            failures.append(
                (label, f"expected solidcraft/{version}, file has solidcraft/{written}")
            )
            continue
        updated += 1
        print(f"update  {label}  (solidcraft/{before} -> solidcraft/{version})")

    for path, design in newer:
        error = (
            f"solidcraft/{format_version(design)} is newer than "
            f"solidcraft/{version}: update the CLI to rewrite it"
        )
        failures.append((display_path(path), error))

    for label, error in failures:
        print(f"failed  {label}\n        {error}", file=sys.stderr)

    if failures:
        print(
            f"\n{updated} design(s) updated; {len(failures)} could not be updated.",
            file=sys.stderr,
        )
        return 1

    current = total - len(stale)
    if not stale:
        print(f"All {total} design(s) are at solidcraft/{version}.")
    else:
        print(
            f"\nUpdated {updated} design(s) to solidcraft/{version}"
            f" ({current} already current)."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
