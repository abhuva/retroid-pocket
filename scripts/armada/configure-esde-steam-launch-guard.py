#!/usr/bin/env python3
"""Install or roll back the Pocket 6 foreground Steam launch definition."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET


HOME = Path.home()
SYSTEMS = HOME / "ES-DE" / "custom_systems" / "es_systems.xml"
WRAPPER = HOME / "retroid-pocket-tools" / "launch-steam-game.sh"
BACKUPS = HOME / "retroid-pocket-backups"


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


def parse_systems() -> ET.ElementTree:
    if not SYSTEMS.is_file():
        raise UserError(f"Missing custom systems file: {SYSTEMS}")
    try:
        parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
        tree = ET.parse(SYSTEMS, parser=parser)
    except (OSError, ET.ParseError) as exc:
        raise UserError(f"Could not parse {SYSTEMS}: {exc}") from exc
    if tree.getroot().tag != "systemList":
        raise UserError(f"Unexpected root element in {SYSTEMS}")
    return tree


def expected_command() -> str:
    return f"{WRAPPER} %ROM%"


def steam_system(root: ET.Element) -> ET.Element | None:
    return next(
        (system for system in root.findall("system") if system.findtext("name") == "steam"),
        None,
    )


def is_configured() -> bool:
    system = steam_system(parse_systems().getroot())
    if system is None:
        return False
    commands = system.findall("command")
    return len(commands) == 1 and (commands[0].text or "").strip() == expected_command()


def new_backup() -> Path:
    stamp = dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S%z")
    backup = BACKUPS / f"esde-steam-launch-guard-{stamp}"
    backup.mkdir(parents=True, exist_ok=False)
    shutil.copy2(SYSTEMS, backup / "es_systems.xml")
    (backup / "state.json").write_text(
        json.dumps({"systems_existed": True}, indent=2) + "\n", encoding="utf-8"
    )
    (backup / "README.txt").write_text(
        "Backup made before installing the foreground Steam launch guard.\n"
        "Restore with configure-esde-steam-launch-guard.py rollback <this-directory> "
        "while ES-DE is stopped.\n",
        encoding="utf-8",
    )
    return backup


def apply() -> None:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before changing the Steam system definition")
    if not WRAPPER.is_file() or not os.access(WRAPPER, os.X_OK):
        raise UserError(f"Launch wrapper is missing or not executable: {WRAPPER}")
    tree = parse_systems()
    root = tree.getroot()
    if is_configured():
        print("Steam launch guard is already configured")
        return
    backup = new_backup()
    for existing in list(root.findall("system")):
        if existing.findtext("name") == "steam":
            root.remove(existing)
    system = ET.SubElement(root, "system")
    for tag, value in (
        ("name", "steam"),
        ("fullname", "Valve Steam"),
        ("path", "%ROMPATH%/steam"),
        ("extension", ".desktop"),
    ):
        ET.SubElement(system, tag).text = value
    command = ET.SubElement(system, "command", {"label": "Steam (RP6 guarded)"})
    command.text = expected_command()
    ET.SubElement(system, "platform").text = "steam"
    ET.SubElement(system, "theme").text = "steam"
    ET.indent(tree, space="    ")
    temporary = SYSTEMS.with_name(SYSTEMS.name + ".rp6-new")
    tree.write(temporary, encoding="utf-8", xml_declaration=True)
    os.chmod(temporary, SYSTEMS.stat().st_mode)
    os.replace(temporary, SYSTEMS)
    print(f"Backup: {backup}")
    print("Installed foreground Steam launch guard")


def status() -> None:
    require_armada()
    print(f"Wrapper: {'ready' if WRAPPER.is_file() and os.access(WRAPPER, os.X_OK) else 'missing'}")
    print(f"Steam system: {'guarded foreground' if is_configured() else 'not guarded'}")


def rollback(path_arg: str) -> None:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before rolling back")
    backup = Path(path_arg).expanduser().resolve()
    try:
        backup.relative_to(BACKUPS.resolve())
    except ValueError as exc:
        raise UserError(f"Backup must be inside {BACKUPS}") from exc
    saved = backup / "es_systems.xml"
    if not saved.is_file() or not (backup / "state.json").is_file():
        raise UserError(f"Not a Steam launch-guard backup: {backup}")
    temporary = SYSTEMS.with_name(SYSTEMS.name + ".rp6-new")
    shutil.copy2(saved, temporary)
    os.replace(temporary, SYSTEMS)
    print(f"Restored: {backup}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("status")
    subparsers.add_parser("apply")
    restore = subparsers.add_parser("rollback")
    restore.add_argument("backup")
    args = parser.parse_args()
    try:
        if args.command == "status":
            status()
        elif args.command == "apply":
            apply()
        else:
            rollback(args.backup)
    except UserError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
