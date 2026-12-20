"""Reproducible font fetcher for the hygrothermograph-calendar 1-bit pixel UI.

Downloads pinned BDF bitmap fonts into ../fonts/ (gitignored) and verifies SHA-256.
Usage:
    python hygrothermograph-calendar/ui/scripts/fetch_fonts.py
"""

from __future__ import annotations

import gzip
import hashlib
from pathlib import Path
import urllib.request
import zipfile

SCRIPT_DIR = Path(__file__).resolve().parent
FONTS_DIR = SCRIPT_DIR.parent / "fonts"

FONTS = [
    {
        "name": "Fusion Pixel 12px Proportional (zh_hans)",
        "version": "2026.11.10",
        "url": "https://github.com/TakWolf/fusion-pixel-font/releases/download/2026.11.10/fusion-pixel-font-12px-proportional-bdf-v2026.11.10.zip",
        "archive_type": "zip",
        "archive_entry": "fusion-pixel-12px-proportional-zh_hans.bdf",
        "dest": FONTS_DIR / "fusion12" / "fusion-pixel-12px-proportional-zh_hans.bdf",
        "sha256": "75DF0E2EBE47DB3DCD11444F58D9540010C0F691DFA75EDE6BCC78B269C59085",
    },
    {
        "name": "GNU Unifont 16px",
        "version": "16.0.02",
        "url": "https://unifoundry.com/pub/unifont/unifont-16.0.02/font-builds/unifont-16.0.02.bdf.gz",
        "archive_type": "gz",
        "dest": FONTS_DIR / "unifont" / "unifont-16.bdf",
        "sha256": "2F4C7AE19E2219E54EE88778F850FAC5680FAB5CB84BFCC75D2F4B508163558B",
    },
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def ensure_font(font: dict) -> None:
    dest: Path = font["dest"]
    expected: str = font["sha256"]

    if dest.exists():
        actual = sha256_file(dest)
        if actual == expected:
            print(f"[ok] {font['name']} already verified ({actual[:12]}...)")
            return
        print(f"[warn] SHA-256 mismatch for {dest}, re-downloading...")

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_archive = dest.with_suffix(dest.suffix + "." + font["archive_type"])
    print(f"[download] {font['name']} ({font['version']})...")
    urllib.request.urlretrieve(font["url"], tmp_archive)

    try:
        if font["archive_type"] == "gz":
            with gzip.open(tmp_archive, "rb") as src:
                dest.write_bytes(src.read())
        elif font["archive_type"] == "zip":
            with zipfile.ZipFile(tmp_archive, "r") as zf:
                entry = font["archive_entry"]
                dest.write_bytes(zf.read(entry))
    finally:
        if tmp_archive.exists():
            tmp_archive.unlink()

    actual = sha256_file(dest)
    if actual != expected:
        raise RuntimeError(
            f"SHA-256 verification failed for {font['name']}: "
            f"expected {expected}, got {actual}"
        )
    print(f"[verified] {font['name']} -> {dest} ({actual[:12]}...)")


def main() -> None:
    for font in FONTS:
        ensure_font(font)
    print("All pinned BDF fonts are ready.")


if __name__ == "__main__":
    main()
