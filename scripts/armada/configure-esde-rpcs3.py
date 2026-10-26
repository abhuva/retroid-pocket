#!/usr/bin/env python3
"""Install or roll back the Pocket 6 RPCS3/Terraria ES-DE integration."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET


HOME = Path.home()
SYSTEMS = HOME / "ES-DE" / "custom_systems" / "es_systems.xml"
GAMELISTS = HOME / "ES-DE" / "gamelists"
GAMELIST = GAMELISTS / "ps3" / "gamelist.xml"
MEDIA = HOME / "ES-DE" / "downloaded_media" / "ps3"
MEDIA_STAGE = HOME / "retroid-pocket-tools" / "rpcs3-terraria-media"
WRAPPER = HOME / "retroid-pocket-tools" / "launch-rpcs3-game.sh"
APP = HOME / "Applications" / "RPCS3.AppImage"
PROFILE = APP.with_name(APP.name + ".home") / ".config" / "rpcs3" / "input_configs" / "global" / "RP6.yml"
SOURCE_IMAGE = HOME / "retroid-pocket-trials" / "rpcs3" / "Terraria.iso"
ROM = HOME / "ROMs" / "ps3" / "Terraria.iso"
BACKUPS = HOME / "retroid-pocket-backups"
GAME_SHA256 = "0b360c76e908a37904e3a6e82b87b55fb62bb92eca982369e6edd0ecb3562c9b"
MEDIA_FILES = {
    "Terraria-cover.png": MEDIA / "covers" / "Terraria.png",
    "Terraria-marquee.png": MEDIA / "marquees" / "Terraria.png",
    "Terraria-screenshot.png": MEDIA / "screenshots" / "Terraria.png",
}


class UserError(RuntimeError):
    pass


def require_armada() -> None:
    model = Path("/proc/device-tree/model")
    detected = model.read_bytes().replace(b"\0", b"").decode(errors="replace") if model.exists() else ""
    if "Retroid Pocket 6" not in detected or os.uname().machine != "aarch64":
        raise UserError("This helper is only intended for the inspected ARM64 Retroid Pocket 6")


def esde_running() -> bool:
    return subprocess.run(
        ["pgrep", "-x", "es-de"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    ).returncode == 0


def digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def verified_rom() -> Path:
    existing = [path for path in (SOURCE_IMAGE, ROM) if path.is_file()]
    if len(existing) != 1:
        raise UserError(f"Expected the verified image at exactly one of {SOURCE_IMAGE} or {ROM}")
    if digest(existing[0]) != GAME_SHA256:
        raise UserError(f"Terraria image checksum mismatch: {existing[0]}")
    return existing[0]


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


def ps3_configured() -> bool:
    systems = [
        item for item in parse_systems().getroot().findall("system")
        if item.findtext("name") == "ps3"
    ]
    if len(systems) != 1:
        return False
    command = systems[0].find("command")
    return (
        systems[0].findtext("path") == "%ROMPATH%/ps3"
        and systems[0].findtext("platform") == "ps3"
        and command is not None
        and (command.text or "").strip() == expected_command()
    )


def copy_optional(source: Path, destination: Path) -> bool:
    if not source.exists():
        return False
    if source.is_dir():
        shutil.copytree(source, destination)
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
    return True


def new_backup(prefix: str = "esde-rpcs3") -> Path:
    stamp = dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S%z")
    backup = BACKUPS / f"{prefix}-{stamp}"
    backup.mkdir(parents=True, exist_ok=False)
    shutil.copy2(SYSTEMS, backup / "es_systems.xml")
    shutil.copytree(GAMELISTS, backup / "gamelists")
    state = {
        "systems_existed": True,
        "gamelists_existed": True,
        "media_existed": copy_optional(MEDIA, backup / "ps3-media"),
        "wrapper_existed": copy_optional(WRAPPER, backup / "launch-rpcs3-game.sh"),
        "source_image_existed": SOURCE_IMAGE.is_file(),
        "target_image_existed": ROM.is_file(),
    }
    (backup / "state.json").write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    (backup / "README.txt").write_text(
        "Backup made before integrating RPCS3 and Terraria with ES-DE.\n"
        "It contains every gamelist, the custom systems file, and the affected wrapper/media.\n"
        "The private game image is not copied; rollback moves the verified image to its prior path.\n"
        "Restore with configure-esde-rpcs3.py rollback <this-directory> while ES-DE is stopped.\n",
        encoding="utf-8",
    )
    return backup


def write_systems(tree: ET.ElementTree) -> None:
    root = tree.getroot()
    for existing in list(root.findall("system")):
        if existing.findtext("name") == "ps3":
            root.remove(existing)
    system = ET.SubElement(root, "system")
    for tag, value in (
        ("name", "ps3"),
        ("fullname", "Sony PlayStation 3"),
        ("path", "%ROMPATH%/ps3"),
        ("extension", ".iso .ISO"),
    ):
        ET.SubElement(system, tag).text = value
    command = ET.SubElement(system, "command", {"label": "RPCS3 (Standalone)"})
    command.text = expected_command()
    ET.SubElement(system, "platform").text = "ps3"
    ET.SubElement(system, "theme").text = "ps3"
    ET.indent(tree, space="    ")
    temporary = SYSTEMS.with_name(SYSTEMS.name + ".rp6-new")
    tree.write(temporary, encoding="utf-8", xml_declaration=True)
    os.chmod(temporary, SYSTEMS.stat().st_mode)
    os.replace(temporary, SYSTEMS)


def write_gamelist() -> None:
    root = ET.Element("gameList")
    game = ET.SubElement(root, "game")
    values = (
        ("path", "./Terraria.iso"),
        ("name", "Terraria"),
        ("desc", "Dig, build, explore, and fight through a procedurally generated sandbox world. Gather materials, craft equipment and structures, and face creatures alone or with local companions."),
        ("releasedate", "20150615T000000"),
        ("developer", "Engine Software"),
        ("publisher", "505 Games"),
        ("genre", "Action / Adventure / Sandbox"),
        ("players", "1-4"),
        ("nomultiscrape", "true"),
    )
    for tag, value in values:
        ET.SubElement(game, tag).text = value
    tree = ET.ElementTree(root)
    ET.indent(tree, space="\t")
    GAMELIST.parent.mkdir(parents=True, exist_ok=True)
    temporary = GAMELIST.with_name(GAMELIST.name + ".rp6-new")
    tree.write(temporary, encoding="utf-8", xml_declaration=True)
    os.replace(temporary, GAMELIST)


def integration_ready() -> bool:
    try:
        profile_text = PROFILE.read_text(encoding="utf-8")
        return (
            ps3_configured()
            and ROM.is_file()
            and digest(ROM) == GAME_SHA256
            and GAMELIST.is_file()
            and WRAPPER.is_file()
            and os.access(WRAPPER, os.X_OK)
            and all(path.is_file() for path in MEDIA_FILES.values())
            and 'PS Button: "Back&Start,Guide"' in profile_text
        )
    except (OSError, UserError):
        return False


def apply() -> None:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before changing its RPCS3 integration")
    if integration_ready():
        print("RPCS3/Terraria ES-DE integration is already configured")
        return
    if not APP.is_file() or not os.access(APP, os.X_OK):
        raise UserError(f"RPCS3 AppImage is missing or not executable: {APP}")
    if not PROFILE.is_file():
        raise UserError(f"RPCS3 controller profile is missing: {PROFILE}")
    if not WRAPPER.is_file() or not os.access(WRAPPER, os.X_OK):
        raise UserError(f"Launch wrapper is missing or not executable: {WRAPPER}")
    for staged in MEDIA_FILES:
        if not (MEDIA_STAGE / staged).is_file():
            raise UserError(f"Staged frontend artwork is missing: {MEDIA_STAGE / staged}")
    current_image = verified_rom()
    tree = parse_systems()
    backup = new_backup()
    if current_image == SOURCE_IMAGE:
        ROM.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(SOURCE_IMAGE, ROM)
    write_systems(tree)
    write_gamelist()
    for staged, destination in MEDIA_FILES.items():
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(MEDIA_STAGE / staged, destination)
    print(f"Backup: {backup}")
    print("Installed the PS3 system, Terraria metadata/artwork, and foreground RPCS3 launch path")


def status() -> None:
    require_armada()
    image = "missing"
    for candidate in (ROM, SOURCE_IMAGE):
        if candidate.is_file():
            image = f"verified at {candidate}" if digest(candidate) == GAME_SHA256 else f"checksum mismatch at {candidate}"
            break
    profile_combo = False
    if PROFILE.is_file():
        profile_combo = 'PS Button: "Back&Start,Guide"' in PROFILE.read_text(encoding="utf-8")
    print(f"RPCS3 AppImage: {'ready' if APP.is_file() and os.access(APP, os.X_OK) else 'missing'}")
    print(f"RP6 controller and exit combo: {'ready' if profile_combo else 'not ready'}")
    print(f"Terraria image: {image}")
    print(f"Foreground wrapper: {'ready' if WRAPPER.is_file() and os.access(WRAPPER, os.X_OK) else 'missing'}")
    print(f"PS3 system definition: {'ready' if ps3_configured() else 'not ready'}")
    print(f"Terraria gamelist: {'ready' if GAMELIST.is_file() else 'missing'}")
    print(f"Frontend artwork: {'ready' if all(path.is_file() for path in MEDIA_FILES.values()) else 'incomplete'}")


def replace_from_backup(saved: Path, target: Path) -> None:
    if target.exists():
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()
    if saved.is_dir():
        shutil.copytree(saved, target)
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(saved, target)


def rollback(path_arg: str) -> None:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before rolling back")
    backup = Path(path_arg).expanduser().resolve()
    try:
        backup.relative_to(BACKUPS.resolve())
    except ValueError as exc:
        raise UserError(f"Backup must be inside {BACKUPS}") from exc
    state_path = backup / "state.json"
    if not state_path.is_file() or not (backup / "es_systems.xml").is_file() or not (backup / "gamelists").is_dir():
        raise UserError(f"Not an RPCS3 ES-DE backup: {backup}")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    safety = new_backup("pre-rpcs3-rollback")
    replace_from_backup(backup / "es_systems.xml", SYSTEMS)
    replace_from_backup(backup / "gamelists", GAMELISTS)
    if state["media_existed"]:
        replace_from_backup(backup / "ps3-media", MEDIA)
    elif MEDIA.exists():
        shutil.rmtree(MEDIA)
    if state["wrapper_existed"]:
        replace_from_backup(backup / "launch-rpcs3-game.sh", WRAPPER)
    elif WRAPPER.exists():
        WRAPPER.unlink()
    if state["source_image_existed"] and not state["target_image_existed"] and ROM.is_file():
        if digest(ROM) != GAME_SHA256:
            raise UserError(f"Refusing to move a changed image during rollback: {ROM}")
        SOURCE_IMAGE.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(ROM, SOURCE_IMAGE)
    print(f"Pre-rollback safety backup: {safety}")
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
    except (OSError, UserError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
