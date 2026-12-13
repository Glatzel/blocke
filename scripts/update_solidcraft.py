"""Validate and update SolidCraft design JSON files.

SolidCraft keeps a design as plain-text JSON tagged with the version of the
format it was written in, for example ``"format": "solidcraft/88"``, and a
design from an older build may also list migrations in ``format_pending``.
Opening such a design and saving it again rewrites it in the current format;
the CLI writes nothing when a feature fails to rebuild, so a failed update
leaves the design exactly as it was.

The CLI is the globally installed ``solidcraft`` tool.  Set ``SOLIDCRAFT_CLI``
to use another binary, such as one from a project environment.

Usage::

    python scripts/update_solidcraft.py                  # update stale designs
    python scripts/update_solidcraft.py --check          # exit 1 if stale/invalid
    python scripts/update_solidcraft.py --dry-run        # preview stale updates
    python scripts/update_solidcraft.py --validate model # eval & check geometry
    python scripts/update_solidcraft.py --keep-bak       # keep SolidCraft .bak
"""

import argparse
import json
import ntpath
import os
import pathlib
import posixpath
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
    """Return ``(design, error)`` for ``path``."""
    try:
        with path.open(encoding="utf-8") as handle:
            design = json.load(handle)
    except OSError as exc:
        return None, f"could not read file: {exc}"
    except ValueError as exc:
        return None, f"invalid JSON: {exc}"
    if not isinstance(design, dict):
        return None, "top-level JSON value is not an object"
    if format_version(design) is None:
        raw = design.get(FORMAT_KEY)
        return None, f"missing or invalid {FORMAT_KEY!r} header ({raw!r})"
    return design, None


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


def discover_designs(targets):
    """Return ``(designs, invalid)`` for all ``*.json`` files in ``targets``."""
    seen = set()
    designs = []
    invalid = []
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
            seen.add(resolved)
            design, error = read_design(path)
            if error is not None:
                invalid.append((path, error))
            else:
                designs.append((path, design))
    return designs, invalid


def sort_by_links(designs):
    """Order referenced designs before assemblies that link to them."""
    by_resolved = {path.resolve(): (path, design) for path, design in designs}
    deps = {}
    for resolved, (path, design) in by_resolved.items():
        links = design.get("links")
        linked = set()
        if isinstance(links, dict):
            for entry in links.values():
                if not isinstance(entry, dict):
                    continue
                rel = entry.get("path")
                if not isinstance(rel, str) or not rel:
                    continue
                candidate = (path.parent / rel).resolve()
                if candidate in by_resolved and candidate != resolved:
                    linked.add(candidate)
        deps[resolved] = linked

    ordered = []
    state = {}

    def visit(node):
        mark = state.get(node)
        if mark == 2:
            return
        if mark == 1:
            return
        state[node] = 1
        for dep in sorted(deps[node], key=lambda p: display_path(p)):
            visit(dep)
        state[node] = 2
        ordered.append(by_resolved[node])

    for node in sorted(by_resolved, key=lambda p: display_path(p)):
        visit(node)
    return ordered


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
            encoding="utf-8",
            errors="replace",
        )
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            raise SystemExit(f"could not ask {cli} which format it writes:\n{detail}")
        design, error = read_design(probe)
        if error is not None:
            raise SystemExit(f"{cli} wrote an unreadable probe design: {error}")
        return format_version(design)


def update(cli, path, keep_bak=False):
    """Re-save one design in place, returning an error message or None."""
    bak = path.with_name(path.name + ".bak")
    bak_existed = bak.exists()
    result = subprocess.run(
        [cli, "run", "--in", str(path), "--save", str(path), "--quiet"],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        return detail or f"{cli} exited with {result.returncode}"
    ensure_final_newline(path)
    if not keep_bak and not bak_existed and bak.exists():
        bak.unlink()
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


def is_absolute_link(link_path):
    """Return True if ``link_path`` is an absolute POSIX or Windows path."""
    return (
        posixpath.isabs(link_path)
        or ntpath.isabs(link_path)
        or (len(link_path) >= 2 and link_path[1] == ":" and link_path[0].isalpha())
    )


def check_link_paths(design):
    """Return error strings for any absolute paths in ``design['links']``."""
    links = design.get("links")
    if not isinstance(links, dict):
        return []
    errors = []
    for key, entry in links.items():
        if not isinstance(entry, dict):
            continue
        link_path = entry.get("path")
        if isinstance(link_path, str) and is_absolute_link(link_path):
            errors.append(f"link {key!r} uses absolute path {link_path!r}")
    return errors


def eval_design(cli, path, allow_warnings=False):
    """Run ``solidcraft eval`` on ``path`` and return ``(body_count, errors)``."""
    result = subprocess.run(
        [cli, "eval", "--in", str(path)],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        return 0, [detail or f"{cli} eval exited with {result.returncode}"]
    try:
        report = json.loads(result.stdout)
    except ValueError as exc:
        return 0, [f"could not parse eval output: {exc}"]

    errors = []
    body_count = report.get("body_count", 0)
    if body_count < 1:
        errors.append(f"expected at least 1 body, got {body_count}")
    open_skipped = (report.get("total") or {}).get("open_bodies_skipped", 0)
    if open_skipped:
        errors.append(f"open_bodies_skipped={open_skipped}")
    open_bodies = [
        body.get("name", "<unnamed>")
        for body in report.get("bodies", [])
        if not body.get("closed")
    ]
    if open_bodies:
        errors.append(f"open body/bodies: {', '.join(open_bodies)}")
    for item in report.get("timeline", []):
        name = item.get("name", "<unnamed>")
        if item.get("error"):
            errors.append(f"feature {name} error: {item['error']}")
        if not allow_warnings and item.get("warning"):
            errors.append(f"feature {name} warning: {item['warning']}")
    return body_count, errors


def print_invalid(invalid):
    """Print invalid design discovery errors to stderr."""
    for path, reason in invalid:
        print(f"invalid {display_path(path)}\n        {reason}", file=sys.stderr)


def run_check_or_dry_run(designs, invalid, version, check_mode):
    """Report format status without modifying files."""
    stale = []
    newer = []
    for path, design in designs:
        state = classify(design, version)
        if state == "stale":
            stale.append((path, design))
        elif state == "newer":
            newer.append((path, design))

    for path, design in stale:
        pending = design.get("format_pending") or []
        detail = f"solidcraft/{format_version(design)} -> solidcraft/{version}"
        if pending:
            detail += f", pending: {', '.join(pending)}"
        print(f"stale   {display_path(path)}  ({detail})")
    for path, design in newer:
        print(
            f"newer   {display_path(path)}  (solidcraft/{format_version(design)} "
            f"is newer than this CLI's solidcraft/{version})"
        )
    print_invalid(invalid)

    total = len(designs)
    if invalid or newer or (check_mode and stale):
        current = total - len(stale) - len(newer)
        print(
            f"\n{len(stale)} of {total} design(s) need updating"
            f" ({current} current, {len(newer)} newer, {len(invalid)} invalid)."
        )
        return 1
    if stale:
        current = total - len(stale)
        print(
            f"\nDry run: {len(stale)} of {total} design(s) would be updated"
            f" ({current} already current)."
        )
        return 0
    print(f"\nAll {total} design(s) are at solidcraft/{version}.")
    return 0


def run_validate(cli, designs, invalid, version, check_mode, allow_warnings):
    """Evaluate all designs without modifying files and enforce geometry checks."""
    print_invalid(invalid)
    failures = [(display_path(path), [reason]) for path, reason in invalid]
    stale_count = 0

    for path, design in designs:
        label = display_path(path)
        file_ver = format_version(design)
        state = classify(design, version)
        errors = []

        if state == "newer":
            errors.append(
                f"solidcraft/{file_ver} is newer than this CLI's solidcraft/{version}"
            )
        elif state == "stale":
            stale_count += 1
            if check_mode:
                pending = design.get("format_pending") or []
                detail = f"stale format solidcraft/{file_ver} -> solidcraft/{version}"
                if pending:
                    detail += f" (pending: {', '.join(pending)})"
                errors.append(detail)

        errors.extend(check_link_paths(design))
        body_count, eval_errors = eval_design(cli, path, allow_warnings=allow_warnings)
        errors.extend(eval_errors)

        if errors:
            failures.append((label, errors))
            continue

        note = ""
        if state == "stale":
            note = f"; CLI writes solidcraft/{version}"
        print(
            f"ok      {label}  (solidcraft/{file_ver}, {body_count} bodies, closed{note})"
        )

    for label, errors in failures:
        joined = "\n        ".join(errors)
        print(f"failed  {label}\n        {joined}", file=sys.stderr)

    total = len(designs) + len(invalid)
    if failures:
        print(
            f"\nValidation failed for {len(failures)} of {total} design(s).",
            file=sys.stderr,
        )
        return 1
    suffix = f" ({stale_count} older format)" if stale_count else ""
    print(f"\nValidated {len(designs)} design(s) successfully{suffix}.")
    return 0


def run_update(cli, designs, invalid, version, keep_bak):
    """Rewrite stale designs in place using the installed CLI."""
    print_invalid(invalid)
    failures = [(display_path(path), reason) for path, reason in invalid]
    updated = 0
    stale_count = 0

    for path, design in designs:
        state = classify(design, version)
        if state == "current":
            continue
        label = display_path(path)
        if state == "newer":
            msg = (
                f"solidcraft/{format_version(design)} is newer than "
                f"solidcraft/{version}: update the CLI to rewrite it"
            )
            failures.append((label, msg))
            continue

        stale_count += 1
        before = format_version(design)
        error = update(cli, path, keep_bak=keep_bak)
        if error:
            failures.append((label, error))
            continue
        reloaded, read_err = read_design(path)
        if read_err is not None:
            failures.append((label, f"post-update read failed: {read_err}"))
            continue
        if classify(reloaded, version) != "current":
            written = format_version(reloaded)
            pending = reloaded.get("format_pending") or []
            msg = (
                f"expected clean solidcraft/{version}, got solidcraft/{written}"
                f" (pending={pending})"
            )
            failures.append((label, msg))
            continue
        updated += 1
        print(f"update  {label}  (solidcraft/{before} -> solidcraft/{version})")

    for label, error in failures:
        print(f"failed  {label}\n        {error}", file=sys.stderr)

    if failures:
        print(
            f"\n{updated} design(s) updated; {len(failures)} could not be updated.",
            file=sys.stderr,
        )
        return 1

    current = len(designs) - stale_count
    if stale_count == 0:
        print(f"All {len(designs)} design(s) are at solidcraft/{version}.")
    else:
        print(
            f"\nUpdated {updated} design(s) to solidcraft/{version}"
            f" ({current} already current)."
        )
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Validate and update SolidCraft design JSON files.",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help=(
            "design files or folders to inspect (default: model and "
            "bike-speedometer/enclosure)"
        ),
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="exit 1 if any design is stale, newer, or invalid, writing nothing",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="list stale designs that would be updated, writing nothing",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="evaluate designs and verify closed bodies, no errors/warnings, and relative links",
    )
    parser.add_argument(
        "--allow-warnings",
        action="store_true",
        help="allow timeline feature warnings during --validate",
    )
    parser.add_argument(
        "--keep-bak",
        action="store_true",
        help="preserve newly created *.json.bak files when updating designs",
    )
    args = parser.parse_args(argv)

    targets = [pathlib.Path(p) for p in args.paths] or [
        REPO_ROOT / target for target in DEFAULT_TARGETS
    ]
    designs, invalid = discover_designs(targets)
    if not designs and not invalid:
        print("No SolidCraft design JSON files found.", file=sys.stderr)
        return 1

    designs = sort_by_links(designs)
    cli = find_cli()
    version = current_format(cli)

    if args.validate:
        return run_validate(
            cli,
            designs,
            invalid,
            version,
            check_mode=args.check,
            allow_warnings=args.allow_warnings,
        )
    if args.check or args.dry_run:
        return run_check_or_dry_run(designs, invalid, version, check_mode=args.check)
    return run_update(cli, designs, invalid, version, keep_bak=args.keep_bak)


if __name__ == "__main__":
    sys.exit(main())
