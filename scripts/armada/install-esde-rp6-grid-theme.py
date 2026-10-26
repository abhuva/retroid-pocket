#!/usr/bin/env python3
"""Install or roll back the Retroid Pocket 6 visual grid theme for ES-DE."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET


HOME = Path.home()
ESDE = HOME / "ES-DE"
SETTINGS = ESDE / "settings" / "es_settings.xml"
THEMES = ESDE / "themes"
THEME_NAME = "rp6-visual-grid-es-de"
TARGET = THEMES / THEME_NAME
BASE_THEME = (
    HOME
    / "retroid-pocket-build"
    / "es-de-3.5.0-collections-only"
    / "source"
    / "themes"
    / "linear-es-de"
)
OVERLAY = HOME / "retroid-pocket-tools" / "rp6-grid-theme"
BACKUPS = HOME / "retroid-pocket-backups"

SETTING_VALUES = {
    "Theme": ("string", THEME_NAME),
    "ThemeVariant": ("string", "rp6Stage"),
    "ThemeColorScheme": ("string", "dark"),
    "ThemeFontSize": ("string", "medium"),
    "ThemeAspectRatio": ("string", "automatic"),
    # GamelistBase handles quick-system selection before it passes input to the
    # grid. Disable that shortcut so the patched grid receives L1/R1 for exact
    # visible-page jumps. B still returns to the collection carousel.
    "QuickSystemSelect": ("string", "disabled"),
}

CAPABILITY_BLOCK = """
    <variant name="rp6Grid">
        <label>Retroid seven-cover carousel</label>
        <selectable>true</selectable>
    </variant>
    <variant name="rp6Stage">
        <label>Retroid reflective stage</label>
        <selectable>true</selectable>
    </variant>
"""

THEME_BLOCK = """
    <variant name="rp6Grid">
        <include>./rp6-grid.xml</include>
    </variant>
    <variant name="rp6Stage">
        <include>./rp6-grid.xml</include>
        <include>./rp6-stage.xml</include>
    </variant>
"""


class UserError(RuntimeError):
    pass


def require_armada() -> None:
    model = Path("/proc/device-tree/model")
    detected = (
        model.read_bytes().replace(b"\0", b"").decode(errors="replace")
        if model.exists()
        else ""
    )
    if "Retroid Pocket 6" not in detected:
        raise UserError("This helper is only intended for the inspected Retroid Pocket 6")


def esde_running() -> bool:
    return (
        subprocess.run(
            ["pgrep", "-x", "es-de"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ).returncode
        == 0
    )


def ensure_stopped() -> None:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before applying or rolling back")


def update_setting(text: str, kind: str, name: str, value: str) -> str:
    pattern = re.compile(
        rf'^(?P<indent>\s*)<{re.escape(kind)}\s+name="{re.escape(name)}"\s+'
        rf'value="[^"]*"\s*/>\s*$',
        re.MULTILINE,
    )
    replacement = rf'\g<indent><{kind} name="{name}" value="{value}" />'
    updated, count = pattern.subn(replacement, text)
    if count > 1:
        raise UserError(f"Setting {name} occurs more than once")
    if count == 1:
        return updated
    suffix = "" if text.endswith("\n") else "\n"
    return text + suffix + f'<{kind} name="{name}" value="{value}" />\n'


def setting_value(text: str, kind: str, name: str) -> str | None:
    match = re.search(
        rf'^\s*<{re.escape(kind)}\s+name="{re.escape(name)}"\s+'
        rf'value="([^"]*)"\s*/>\s*$',
        text,
        re.MULTILINE,
    )
    return match.group(1) if match else None


def atomic_write(path: Path, content: str) -> None:
    temporary = path.with_name(path.name + ".rp6-new")
    temporary.write_text(content, encoding="utf-8")
    os.replace(temporary, path)


def new_backup() -> Path:
    stamp = dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S%z")
    target = BACKUPS / f"esde-rp6-grid-{stamp}"
    target.mkdir(parents=True, mode=0o700)
    shutil.copy2(SETTINGS, target / "es_settings.xml")
    existed = TARGET.is_dir()
    if existed:
        shutil.copytree(TARGET, target / "theme")
    (target / "manifest.json").write_text(
        json.dumps({"theme_existed": existed}, indent=2) + "\n", encoding="utf-8"
    )
    (target / "README.txt").write_text(
        "Backup made before installing the RP6 visual grid theme.\n"
        "Restore with install-esde-rp6-grid-theme.py rollback <this-directory>.\n",
        encoding="utf-8",
    )
    return target


def render_capabilities(original: str) -> str:
    if '<variant name="rp6Grid">' in original:
        raise UserError("Base theme unexpectedly already contains the RP6 grid variant")
    changed = original.replace(
        "<themeName>Linear</themeName>", "<themeName>RP6 Visual Grid</themeName>", 1
    )
    if changed == original:
        raise UserError("Could not identify the Linear theme name")
    if changed.count("</themeCapabilities>") != 1:
        raise UserError("Unexpected capabilities.xml structure")
    return changed.replace("</themeCapabilities>", CAPABILITY_BLOCK + "</themeCapabilities>")


def render_theme(original: str) -> str:
    if '<variant name="rp6Grid">' in original:
        raise UserError("Base theme unexpectedly already contains the RP6 grid variant")
    if original.count("</theme>") != 1:
        raise UserError("Unexpected theme.xml structure")
    return original.replace("</theme>", THEME_BLOCK + "</theme>")


def apply() -> int:
    ensure_stopped()
    if not SETTINGS.is_file():
        raise UserError(f"Missing ES-DE settings file: {SETTINGS}")
    for required in (BASE_THEME / "theme.xml", BASE_THEME / "capabilities.xml"):
        if not required.is_file():
            raise UserError(f"Missing base theme file: {required}")
    for required in (
        OVERLAY / "rp6-grid.xml",
        OVERLAY / "rp6-stage.xml",
        OVERLAY / "rp6-assets" / "l1.svg",
        OVERLAY / "rp6-assets" / "r1.svg",
        OVERLAY / "rp6-assets" / "background.svg",
        OVERLAY / "rp6-assets" / "screen-frame.svg",
        OVERLAY / "rp6-assets" / "tile.svg",
        OVERLAY / "rp6-assets" / "selector.svg",
        OVERLAY / "rp6-assets" / "stage-background.svg",
        OVERLAY / "rp6-assets" / "stage-floor-glaze.svg",
        OVERLAY / "rp6-assets" / "stage-screen-frame.svg",
        OVERLAY / "rp6-assets" / "stage-selector.svg",
        OVERLAY / "rp6-assets" / "stage-selected-reflection-shade.svg",
        OVERLAY / "rp6-assets" / "systemart" / "auto-favorites.svg",
        OVERLAY / "rp6-assets" / "systemart" / "auto-lastplayed.svg",
    ):
        if not required.is_file():
            raise UserError(f"Missing theme overlay file: {required}")

    backup = new_backup()
    THEMES.mkdir(parents=True, exist_ok=True)
    staged = THEMES / f".{THEME_NAME}.new"
    try:
        if staged.exists():
            shutil.rmtree(staged)
        shutil.copytree(BASE_THEME, staged)
        shutil.copy2(OVERLAY / "rp6-grid.xml", staged / "rp6-grid.xml")
        shutil.copy2(OVERLAY / "rp6-stage.xml", staged / "rp6-stage.xml")
        shutil.copytree(OVERLAY / "rp6-assets", staged / "rp6-assets")

        capabilities = staged / "capabilities.xml"
        theme = staged / "theme.xml"
        atomic_write(
            capabilities,
            render_capabilities(capabilities.read_text(encoding="utf-8")),
        )
        atomic_write(theme, render_theme(theme.read_text(encoding="utf-8")))
        ET.parse(capabilities)
        ET.parse(theme)
        ET.parse(staged / "rp6-grid.xml")
        ET.parse(staged / "rp6-stage.xml")

        if TARGET.exists():
            shutil.rmtree(TARGET)
        os.replace(staged, TARGET)

        settings = SETTINGS.read_text(encoding="utf-8")
        for name, (kind, value) in SETTING_VALUES.items():
            settings = update_setting(settings, kind, name, value)
        atomic_write(SETTINGS, settings)
    except Exception:
        if staged.exists():
            shutil.rmtree(staged)
        raise

    print(f"Backup: {backup}")
    print(f"Installed theme: {TARGET}")
    print("Selected the Retroid reflective stage variant")
    return 0


def status() -> int:
    require_armada()
    problems: list[str] = []
    if not SETTINGS.is_file():
        problems.append("ES-DE settings file is missing")
        settings = ""
    else:
        settings = SETTINGS.read_text(encoding="utf-8", errors="replace")
    for name, (kind, expected) in SETTING_VALUES.items():
        actual = setting_value(settings, kind, name)
        if actual != expected:
            problems.append(f"setting {name}: expected {expected!r}, found {actual!r}")
    for required in (
        TARGET / "theme.xml",
        TARGET / "capabilities.xml",
        TARGET / "rp6-grid.xml",
        TARGET / "rp6-stage.xml",
        TARGET / "rp6-assets" / "l1.svg",
        TARGET / "rp6-assets" / "r1.svg",
        TARGET / "rp6-assets" / "background.svg",
        TARGET / "rp6-assets" / "screen-frame.svg",
        TARGET / "rp6-assets" / "tile.svg",
        TARGET / "rp6-assets" / "selector.svg",
        TARGET / "rp6-assets" / "stage-background.svg",
        TARGET / "rp6-assets" / "stage-floor-glaze.svg",
        TARGET / "rp6-assets" / "stage-screen-frame.svg",
        TARGET / "rp6-assets" / "stage-selector.svg",
        TARGET / "rp6-assets" / "stage-selected-reflection-shade.svg",
        TARGET / "rp6-assets" / "systemart" / "auto-favorites.svg",
        TARGET / "rp6-assets" / "systemart" / "auto-lastplayed.svg",
    ):
        if not required.is_file():
            problems.append(f"missing theme file: {required}")
    if not problems:
        try:
            ET.parse(TARGET / "theme.xml")
            ET.parse(TARGET / "capabilities.xml")
            ET.parse(TARGET / "rp6-grid.xml")
            ET.parse(TARGET / "rp6-stage.xml")
        except (OSError, ET.ParseError) as exc:
            problems.append(f"theme XML error: {exc}")
    print(f"ES-DE running: {'yes' if esde_running() else 'no'}")
    print(f"Theme configuration valid: {'yes' if not problems else 'no'}")
    for problem in problems:
        print(f"Problem: {problem}")
    return 1 if problems else 0


def rollback(value: str) -> int:
    ensure_stopped()
    backup = Path(value).expanduser().resolve()
    allowed = BACKUPS.resolve()
    if allowed not in backup.parents:
        raise UserError(f"Rollback path must be below {allowed}")
    manifest_path = backup / "manifest.json"
    saved_settings = backup / "es_settings.xml"
    if not manifest_path.is_file() or not saved_settings.is_file():
        raise UserError(f"Not a valid RP6 grid backup: {backup}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    safety = new_backup()
    shutil.copy2(saved_settings, SETTINGS)
    if TARGET.exists():
        shutil.rmtree(TARGET)
    if manifest.get("theme_existed"):
        saved_theme = backup / "theme"
        if not saved_theme.is_dir():
            raise UserError("Backup manifest expects a saved theme, but none is present")
        shutil.copytree(saved_theme, TARGET)
    print(f"Restored: {backup}")
    print(f"Pre-rollback safety backup: {safety}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("apply")
    subparsers.add_parser("status")
    rollback_parser = subparsers.add_parser("rollback")
    rollback_parser.add_argument("backup")
    args = parser.parse_args()
    if args.command == "apply":
        return apply()
    if args.command == "status":
        return status()
    return rollback(args.backup)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ET.ParseError, UserError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
