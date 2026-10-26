#!/usr/bin/env python3
"""Install or roll back the Pocket 6 Miracast launcher for KDE and ES-DE."""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET


HOME = Path.home()
SOURCE = Path(__file__).resolve().parent
TOOLS = HOME / "retroid-pocket-tools"
BACKUPS = HOME / "retroid-pocket-backups"
SYSTEMS = HOME / "ES-DE" / "custom_systems" / "es_systems.xml"
SETTINGS = HOME / "ES-DE" / "settings" / "es_settings.xml"
COLLECTION = HOME / "ES-DE" / "collections" / "custom-Settings.cfg"
MARKER = HOME / "ROMs" / "tools" / "Screen Mirroring.miracast"
GAMELIST = HOME / "ES-DE" / "gamelists" / "tools" / "gamelist.xml"
COVER = HOME / "ES-DE" / "downloaded_media" / "tools" / "covers" / "Screen Mirroring.svg"
WRAPPER = TOOLS / "launch-miracast.sh"
TOGGLE = TOOLS / "toggle-miracast.sh"
FOCUS_SCRIPT = TOOLS / "focus-esde-after-miracast.js"
DESKTOP = HOME / ".local" / "share" / "applications" / "armada-miracast.desktop"
APP_ID = "org.gnome.NetworkDisplays"
COLLECTION_NAME = "Settings"
COLLECTION_ENTRY = "%ROMPATH%/tools/Screen Mirroring.miracast\n"

MANAGED_PATHS = (
    SYSTEMS,
    SETTINGS,
    COLLECTION,
    MARKER,
    GAMELIST,
    COVER,
    WRAPPER,
    TOGGLE,
    FOCUS_SCRIPT,
    DESKTOP,
)


class UserError(RuntimeError):
    pass


def require_armada() -> None:
    model = Path("/proc/device-tree/model")
    detected = model.read_bytes().replace(b"\0", b"").decode(errors="replace") if model.exists() else ""
    if "Retroid Pocket 6" not in detected:
        raise UserError("This helper is only intended for the inspected Retroid Pocket 6")


def esde_running() -> bool:
    return subprocess.run(
        ["pgrep", "-x", "es-de"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    ).returncode == 0


def flatpak_installed() -> bool:
    return subprocess.run(
        ["flatpak", "info", "--user", APP_ID],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ).returncode == 0


def atomic_write(path: Path, content: str, mode: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".rp6-new")
    temporary.write_text(content, encoding="utf-8")
    if mode is not None:
        temporary.chmod(mode)
    os.replace(temporary, path)


def source_file(name: str) -> Path:
    path = SOURCE / name
    if not path.is_file():
        raise UserError(f"Required source file is missing: {path}")
    return path


def new_backup_dir(label: str) -> Path:
    stamp = dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S%z")
    path = BACKUPS / f"esde-miracast-{label}-{stamp}"
    path.mkdir(parents=True, exist_ok=False)
    return path


def make_backup(label: str) -> Path:
    backup = new_backup_dir(label)
    manifest: list[dict[str, str | bool]] = []
    for index, target in enumerate(MANAGED_PATHS):
        item: dict[str, str | bool] = {"target": str(target), "existed": target.is_file()}
        if target.is_file():
            saved = f"file-{index:02d}"
            shutil.copy2(target, backup / saved)
            item["saved"] = saved
        manifest.append(item)
    (backup / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    (backup / "README.txt").write_text(
        "Backup made before changing the Armada Miracast/ES-DE integration.\n"
        "Restore with configure-esde-miracast.py rollback <this-directory>.\n",
        encoding="utf-8",
    )
    return backup


def update_collection_setting(text: str) -> str:
    pattern = re.compile(
        r'^(?P<indent>\s*)<string\s+name="CollectionSystemsCustom"\s+value="([^"]*)"\s*/>\s*$',
        re.MULTILINE,
    )
    match = pattern.search(text)
    if not match:
        raise UserError("CollectionSystemsCustom is missing from ES-DE settings")
    values = [value for value in html.unescape(match.group(2)).split(",") if value]
    if COLLECTION_NAME not in values:
        values.append(COLLECTION_NAME)
    replacement = (
        f'{match.group("indent")}<string name="CollectionSystemsCustom" '
        f'value="{html.escape(",".join(values), quote=True)}" />'
    )
    return text[: match.start()] + replacement + text[match.end() :]


def install_system() -> None:
    try:
        tree = ET.parse(SYSTEMS)
    except (OSError, ET.ParseError) as exc:
        raise UserError(f"Could not parse {SYSTEMS}: {exc}") from exc
    root = tree.getroot()
    matches = [system for system in root.findall("system") if system.findtext("name") == "tools"]
    if matches:
        raise UserError("A tools system already exists; refusing to replace an unrelated definition")

    system = ET.SubElement(root, "system")
    values = (
        ("name", "tools"),
        ("fullname", "Settings & Tools"),
        ("path", "%ROMPATH%/tools"),
        ("extension", ".miracast"),
    )
    for tag, value in values:
        ET.SubElement(system, tag).text = value
    command = ET.SubElement(system, "command", {"label": "Screen Mirroring"})
    command.text = "/var/home/armada/retroid-pocket-tools/toggle-miracast.sh"
    ET.SubElement(system, "platform").text = "pc"
    ET.SubElement(system, "theme").text = "ports"

    ET.indent(tree, space="    ")
    temporary = SYSTEMS.with_name(SYSTEMS.name + ".rp6-new")
    tree.write(temporary, encoding="utf-8", xml_declaration=True)
    os.replace(temporary, SYSTEMS)


def expected_gamelist() -> str:
    root = ET.Element("gameList")
    game = ET.SubElement(root, "game")
    fields = (
        ("path", "./Screen Mirroring.miracast"),
        ("name", "Screen Mirroring"),
        (
            "desc",
            "Mirror Armada's screen and audio to a Miracast television over Wi-Fi Direct. "
            "Select once to open Network Displays and choose the television. Select again to stop "
            "mirroring. Audio follows the TV connection and returns to the Retroid when it ends.",
        ),
        ("genre", "Settings"),
        ("players", "1"),
        ("nomultiscrape", "true"),
    )
    for tag, value in fields:
        ET.SubElement(game, tag).text = value
    ET.indent(root, space="\t")
    return '<?xml version="1.0"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def system_is_installed() -> bool:
    if not SYSTEMS.is_file():
        return False
    try:
        root = ET.parse(SYSTEMS).getroot()
    except (OSError, ET.ParseError):
        return False
    return any(system.findtext("name") == "tools" for system in root.findall("system"))


def collection_setting_has_settings() -> bool:
    if not SETTINGS.is_file():
        return False
    text = SETTINGS.read_text(encoding="utf-8", errors="replace")
    match = re.search(
        r'<string\s+name="CollectionSystemsCustom"\s+value="([^"]*)"\s*/>', text
    )
    if not match:
        return False
    return COLLECTION_NAME in html.unescape(match.group(1)).split(",")


def command_status() -> None:
    require_armada()
    checks = {
        "GNOME Network Displays user Flatpak": flatpak_installed(),
        "audio-routing launcher": WRAPPER.is_file() and os.access(WRAPPER, os.X_OK),
        "background toggle": TOGGLE.is_file() and os.access(TOGGLE, os.X_OK),
        "ES-DE focus helper": FOCUS_SCRIPT.is_file(),
        "KDE application launcher": DESKTOP.is_file(),
        "ES-DE tools system": system_is_installed(),
        "ES-DE Settings collection enabled": collection_setting_has_settings(),
        "ES-DE Settings collection entry": COLLECTION.is_file()
        and COLLECTION.read_text(encoding="utf-8", errors="replace") == COLLECTION_ENTRY,
        "ES-DE launcher marker": MARKER.is_file(),
        "ES-DE launcher metadata": GAMELIST.is_file(),
        "ES-DE launcher artwork": COVER.is_file(),
    }
    print(f"ES-DE running: {'yes' if esde_running() else 'no'}")
    for label, okay in checks.items():
        print(f"{label}: {'yes' if okay else 'no'}")
    print(f"Integration complete: {'yes' if all(checks.values()) else 'no'}")


def command_apply() -> None:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before applying the Miracast integration")
    if not flatpak_installed():
        raise UserError(f"The user Flatpak {APP_ID} is not installed")
    if not SYSTEMS.is_file() or not SETTINGS.is_file():
        raise UserError("The expected ES-DE custom system/settings files are missing")
    if system_is_installed():
        raise UserError("The ES-DE tools system is already installed")

    wrapper_source = source_file("launch-miracast.sh")
    toggle_source = source_file("toggle-miracast.sh")
    focus_source = source_file("focus-esde-after-miracast.js")
    desktop_source = source_file("armada-miracast.desktop")
    cover_source = source_file("rp6-grid-theme/rp6-assets/screen-mirroring.svg")
    backup = make_backup("apply")

    if wrapper_source != WRAPPER:
        WRAPPER.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(wrapper_source, WRAPPER)
    WRAPPER.chmod(0o755)
    if toggle_source != TOGGLE:
        TOGGLE.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(toggle_source, TOGGLE)
    TOGGLE.chmod(0o755)
    if focus_source != FOCUS_SCRIPT:
        FOCUS_SCRIPT.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(focus_source, FOCUS_SCRIPT)
    FOCUS_SCRIPT.chmod(0o644)
    DESKTOP.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(desktop_source, DESKTOP)
    DESKTOP.chmod(0o644)
    COVER.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(cover_source, COVER)
    COVER.chmod(0o644)

    atomic_write(MARKER, "Armada Miracast launcher marker; contains no game payload.\n", 0o644)
    atomic_write(GAMELIST, expected_gamelist(), 0o644)
    atomic_write(COLLECTION, COLLECTION_ENTRY, 0o644)
    settings_text = SETTINGS.read_text(encoding="utf-8", errors="strict")
    atomic_write(SETTINGS, update_collection_setting(settings_text))
    install_system()
    print(f"Backup: {backup}")
    print("Miracast launcher installed for KDE and the ES-DE Settings collection.")


def validate_backup(path: Path) -> Path:
    path = path.expanduser().resolve()
    try:
        path.relative_to(BACKUPS.resolve())
    except ValueError as exc:
        raise UserError(f"Backup must be inside {BACKUPS}") from exc
    if not path.is_dir() or not (path / "manifest.json").is_file():
        raise UserError(f"Not a valid Miracast integration backup: {path}")
    return path


def restore_backup(backup: Path) -> None:
    manifest = json.loads((backup / "manifest.json").read_text(encoding="utf-8"))
    allowed = {str(path) for path in MANAGED_PATHS}
    for item in manifest:
        target = Path(item["target"])
        if str(target) not in allowed:
            raise UserError(f"Backup contains an unexpected target: {target}")
        if item["existed"]:
            saved = backup / item["saved"]
            if not saved.is_file():
                raise UserError(f"Backup payload is missing: {saved}")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(saved, target)
        elif target.is_file():
            target.unlink()


def command_rollback(backup_arg: str) -> None:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before rolling back the Miracast integration")
    backup = validate_backup(Path(backup_arg))
    safety = make_backup("pre-rollback")
    restore_backup(backup)
    print(f"Restored: {backup}")
    print(f"Pre-rollback safety backup: {safety}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("status", help="show integration status without changing anything")
    subparsers.add_parser("apply", help="back up and install the Miracast launchers")
    rollback = subparsers.add_parser("rollback", help="restore a prior integration backup")
    rollback.add_argument("backup")
    args = parser.parse_args()
    try:
        if args.command == "status":
            command_status()
        elif args.command == "apply":
            command_apply()
        else:
            command_rollback(args.backup)
    except (OSError, UserError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
