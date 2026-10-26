#!/usr/bin/env python3
"""Add or roll back Skyrim in the Pocket 6 RPCS3/ES-DE library."""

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
ESDE = HOME / "ES-DE"
SYSTEMS = ESDE / "custom_systems" / "es_systems.xml"
GAMELISTS = ESDE / "gamelists"
GAMELIST = GAMELISTS / "ps3" / "gamelist.xml"
MEDIA = ESDE / "downloaded_media" / "ps3"
MEDIA_STAGE = HOME / "retroid-pocket-tools" / "rpcs3-skyrim-media"
WRAPPER = HOME / "retroid-pocket-tools" / "launch-rpcs3-game.sh"
APP = HOME / "Applications" / "RPCS3.AppImage"
RPCS3_CONFIG = APP.with_name(APP.name + ".home") / ".config" / "rpcs3"
CUSTOM_CONFIG = RPCS3_CONFIG / "custom_configs" / "config_BLUS30778.yml"
SOURCE_IMAGE = HOME / "retroid-pocket-trials" / "rpcs3" / "Skyrim.iso"
ROM = HOME / "ROMs" / "ps3" / "Skyrim.iso"
BACKUPS = HOME / "retroid-pocket-backups"
GAME_SHA256 = "dffa9003a8e4c4000b77ecc421e63854d67b526828006c6d06c23754522e9fa6"
MEDIA_FILES = {
    "Skyrim-cover.jpg": MEDIA / "covers" / "Skyrim.jpg",
    "Skyrim-marquee.png": MEDIA / "marquees" / "Skyrim.png",
    "Skyrim-screenshot.png": MEDIA / "screenshots" / "Skyrim.png",
}
METADATA = (
    ("path", "./Skyrim.iso"),
    ("name", "The Elder Scrolls V: Skyrim"),
    (
        "desc",
        "Explore the province of Skyrim as the Dragonborn in an open-world fantasy role-playing adventure. Develop skills freely, join competing factions, delve into ancient ruins, and confront dragons while shaping the fate of the region.",
    ),
    ("releasedate", "20111111T000000"),
    ("developer", "Bethesda Game Studios"),
    ("publisher", "Bethesda Softworks"),
    ("genre", "Action RPG / Adventure / Open World"),
    ("players", "1"),
    ("nomultiscrape", "true"),
)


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
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def verified_image() -> Path:
    existing = [path for path in (SOURCE_IMAGE, ROM) if path.is_file()]
    if len(existing) != 1:
        raise UserError(f"Expected the Skyrim image at exactly one of {SOURCE_IMAGE} or {ROM}")
    if digest(existing[0]) != GAME_SHA256:
        raise UserError(f"Skyrim image checksum mismatch: {existing[0]}")
    return existing[0]


def parse_xml(path: Path, expected_root: str) -> ET.ElementTree:
    if not path.is_file():
        raise UserError(f"Missing XML file: {path}")
    try:
        parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
        tree = ET.parse(path, parser=parser)
    except (OSError, ET.ParseError) as exc:
        raise UserError(f"Could not parse {path}: {exc}") from exc
    if tree.getroot().tag != expected_root:
        raise UserError(f"Unexpected root element in {path}")
    return tree


def base_ready() -> bool:
    try:
        systems = [
            item for item in parse_xml(SYSTEMS, "systemList").getroot().findall("system")
            if item.findtext("name") == "ps3"
        ]
        if len(systems) != 1:
            return False
        command = systems[0].find("command")
        return (
            APP.is_file()
            and os.access(APP, os.X_OK)
            and WRAPPER.is_file()
            and os.access(WRAPPER, os.X_OK)
            and command is not None
            and (command.text or "").strip() == f"{WRAPPER} %ROM%"
        )
    except (OSError, UserError):
        return False


def skyrim_entry() -> ET.Element | None:
    if not GAMELIST.is_file():
        return None
    root = parse_xml(GAMELIST, "gameList").getroot()
    return next((game for game in root.findall("game") if game.findtext("path") == "./Skyrim.iso"), None)


def metadata_ready() -> bool:
    try:
        entry = skyrim_entry()
        return entry is not None and all(entry.findtext(tag) == value for tag, value in METADATA)
    except (OSError, UserError):
        return False


def custom_config_ready() -> bool:
    try:
        text = CUSTOM_CONFIG.read_text(encoding="utf-8")
        required = (
            "Video:",
            "Renderer: OpenGL",
            "Shader Mode: Async Recompiler (multi-threaded)",
            "Write Color Buffers: true",
        )
        return all(setting in text for setting in required)
    except OSError:
        return False


def copy_optional(source: Path, destination: Path) -> bool:
    if not source.exists():
        return False
    if source.is_dir():
        shutil.copytree(source, destination)
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
    return True


def new_backup(prefix: str = "esde-rpcs3-skyrim") -> Path:
    stamp = dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S%z")
    backup = BACKUPS / f"{prefix}-{stamp}"
    backup.mkdir(parents=True, exist_ok=False)
    shutil.copytree(GAMELISTS, backup / "gamelists")
    state = {
        "media_existed": copy_optional(MEDIA, backup / "ps3-media"),
        "custom_config_existed": copy_optional(CUSTOM_CONFIG, backup / "config_BLUS30778.yml"),
        "source_image_existed": SOURCE_IMAGE.is_file(),
        "target_image_existed": ROM.is_file(),
    }
    (backup / "state.json").write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    (backup / "README.txt").write_text(
        "Backup made before adding Skyrim to the RPCS3 ES-DE library.\n"
        "It contains every gamelist plus the affected PS3 media and per-game config.\n"
        "The private game image is not copied; rollback moves the verified image to its prior path.\n"
        "Restore with configure-esde-rpcs3-skyrim.py rollback <this-directory> while ES-DE is stopped.\n",
        encoding="utf-8",
    )
    return backup


def write_gamelist() -> None:
    if GAMELIST.is_file():
        tree = parse_xml(GAMELIST, "gameList")
        root = tree.getroot()
    else:
        root = ET.Element("gameList")
        tree = ET.ElementTree(root)
    game = next((item for item in root.findall("game") if item.findtext("path") == "./Skyrim.iso"), None)
    if game is None:
        game = ET.SubElement(root, "game")
    for tag, value in METADATA:
        element = game.find(tag)
        if element is None:
            element = ET.SubElement(game, tag)
        element.text = value
    ET.indent(tree, space="\t")
    GAMELIST.parent.mkdir(parents=True, exist_ok=True)
    temporary = GAMELIST.with_name(GAMELIST.name + ".rp6-new")
    tree.write(temporary, encoding="utf-8", xml_declaration=True)
    os.replace(temporary, GAMELIST)


def write_custom_config() -> None:
    CUSTOM_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    temporary = CUSTOM_CONFIG.with_name(CUSTOM_CONFIG.name + ".rp6-new")
    temporary.write_text(
        "Video:\n"
        "  Renderer: OpenGL\n"
        "  Shader Mode: Async Recompiler (multi-threaded)\n"
        "  Write Color Buffers: true\n",
        encoding="utf-8",
    )
    os.chmod(temporary, 0o600)
    os.replace(temporary, CUSTOM_CONFIG)


def integration_ready(verify_hash: bool = True) -> bool:
    try:
        return (
            base_ready()
            and ROM.is_file()
            and (not verify_hash or digest(ROM) == GAME_SHA256)
            and metadata_ready()
            and custom_config_ready()
            and all(path.is_file() for path in MEDIA_FILES.values())
        )
    except (OSError, UserError):
        return False


def apply() -> None:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before adding Skyrim")
    if integration_ready():
        print("Skyrim RPCS3/ES-DE integration is already configured")
        return
    if not base_ready():
        raise UserError("The verified RPCS3/ES-DE base integration is not ready")
    for staged in MEDIA_FILES:
        if not (MEDIA_STAGE / staged).is_file():
            raise UserError(f"Staged frontend artwork is missing: {MEDIA_STAGE / staged}")
    current_image = verified_image()
    backup = new_backup()
    if current_image == SOURCE_IMAGE:
        ROM.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(SOURCE_IMAGE, ROM)
    write_gamelist()
    write_custom_config()
    for staged, destination in MEDIA_FILES.items():
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(MEDIA_STAGE / staged, destination)
    print(f"Backup: {backup}")
    print("Installed Skyrim metadata/artwork and its validated RPCS3 video overrides")


def status() -> None:
    require_armada()
    image = "missing"
    for candidate in (ROM, SOURCE_IMAGE):
        if candidate.is_file():
            image = f"verified at {candidate}" if digest(candidate) == GAME_SHA256 else f"checksum mismatch at {candidate}"
            break
    print(f"RPCS3/ES-DE base: {'ready' if base_ready() else 'not ready'}")
    print(f"Skyrim BLUS30778 image: {image}")
    print(f"Skyrim metadata: {'ready' if metadata_ready() else 'missing'}")
    print(f"Skyrim frontend artwork: {'ready' if all(path.is_file() for path in MEDIA_FILES.values()) else 'incomplete'}")
    print(f"Skyrim validated video overrides: {'ready' if custom_config_ready() else 'missing'}")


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
    if not state_path.is_file() or not (backup / "gamelists").is_dir():
        raise UserError(f"Not a Skyrim RPCS3 ES-DE backup: {backup}")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    safety = new_backup("pre-skyrim-rollback")
    replace_from_backup(backup / "gamelists", GAMELISTS)
    if state["media_existed"]:
        replace_from_backup(backup / "ps3-media", MEDIA)
    elif MEDIA.exists():
        shutil.rmtree(MEDIA)
    if state["custom_config_existed"]:
        replace_from_backup(backup / "config_BLUS30778.yml", CUSTOM_CONFIG)
    elif CUSTOM_CONFIG.exists():
        CUSTOM_CONFIG.unlink()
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
