#!/usr/bin/env python3
"""Install the verified 2026-10-16 PS2 Spider-Man metadata/media batch."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET


HOME = Path.home()
ESDE = HOME / "ES-DE"
ROMS = HOME / "ROMs" / "ps2"
GAMELIST = ESDE / "gamelists" / "ps2" / "gamelist.xml"
MEDIA = ESDE / "downloaded_media" / "ps2"
STAGING = HOME / "retroid-pocket-tools" / "ps2-spider-man-media"
BACKUPS = HOME / "retroid-pocket-backups"

GAMES = {
    "Spider-Man 3 (USA).iso": {
        "name": "Spider-Man 3",
        "desc": (
            "Based on the 2007 film, this open-world action adventure sends "
            "Spider-Man across Manhattan against Venom, New Goblin, Sandman, "
            "and additional villains from the Marvel comics. Switch between "
            "the classic red suit and the stronger but more aggressive black "
            "suit while completing story missions and city activities."
        ),
        "rating": "0.5",
        "releasedate": "20070504T000000",
        "developer": "Vicarious Visions",
        "publisher": "Activision",
        "genre": "Action / Adventure / Platformer",
        "players": "1",
        "image": "../../downloaded_media/ps2/covers/Spider-Man 3 (USA).png",
        "screenshot": "../../downloaded_media/ps2/screenshots/Spider-Man 3 (USA).png",
        "marquee": "../../downloaded_media/ps2/marquees/Spider-Man 3 (USA).png",
        "nomultiscrape": "true",
    },
    "Ultimate Spider-Man - Limited Edition (USA).iso": {
        "name": "Ultimate Spider-Man: Limited Edition",
        "desc": (
            "A cel-shaded open-world action adventure based on Marvel's "
            "Ultimate Spider-Man comics. Alternate between Spider-Man's "
            "acrobatic web-swinging and Venom's destructive strength while "
            "following an original story by Brian Michael Bendis. This "
            "PlayStation 2 Limited Edition adds behind-the-scenes bonus content."
        ),
        "rating": "0.74",
        "releasedate": "20050926T000000",
        "developer": "Treyarch",
        "publisher": "Activision",
        "genre": "Action / Adventure / Platformer",
        "players": "1",
        "image": "../../downloaded_media/ps2/covers/Ultimate Spider-Man - Limited Edition (USA).png",
        "screenshot": "../../downloaded_media/ps2/screenshots/Ultimate Spider-Man - Limited Edition (USA).png",
        "marquee": "../../downloaded_media/ps2/marquees/Ultimate Spider-Man - Limited Edition (USA).png",
        "nomultiscrape": "true",
    },
}

MEDIA_FILES = {
    ("covers", "Spider-Man 3 (USA).png"),
    ("screenshots", "Spider-Man 3 (USA).png"),
    ("marquees", "Spider-Man 3 (USA).png"),
    ("covers", "Ultimate Spider-Man - Limited Edition (USA).png"),
    ("screenshots", "Ultimate Spider-Man - Limited Edition (USA).png"),
    ("marquees", "Ultimate Spider-Man - Limited Edition (USA).png"),
}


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
    return subprocess.run(
        ["pgrep", "-x", "es-de"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ).returncode == 0


def normalized_path(value: str) -> str:
    value = value.strip().replace("\\", "/")
    while value.startswith("./"):
        value = value[2:]
    return PurePosixPath(value).as_posix()


def find_entry(root: ET.Element, filename: str) -> ET.Element | None:
    for entry in root.findall("game"):
        if normalized_path(entry.findtext("path") or "") == filename:
            return entry
    return None


def set_field(entry: ET.Element, field: str, value: str) -> None:
    node = entry.find(field)
    if node is None:
        node = ET.SubElement(entry, field)
    node.text = value


def write_gamelist(tree: ET.ElementTree) -> None:
    mode = GAMELIST.stat().st_mode
    ET.indent(tree, space="    ")
    temporary = GAMELIST.with_name(f".{GAMELIST.name}.ps2-spider-man.tmp")
    tree.write(temporary, encoding="utf-8", xml_declaration=True)
    os.chmod(temporary, mode)
    os.replace(temporary, GAMELIST)


def new_backup() -> Path:
    stamp = dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S%z")
    backup = BACKUPS / f"esde-ps2-spider-man-{stamp}"
    backup.mkdir(parents=True, mode=0o700)
    shutil.copy2(GAMELIST, backup / "gamelist.xml")
    records = []
    for media_type, filename in sorted(MEDIA_FILES):
        destination = MEDIA / media_type / filename
        record = {
            "media_type": media_type,
            "filename": filename,
            "existed": destination.is_file(),
        }
        if destination.is_file():
            saved = backup / "media" / media_type / filename
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(destination, saved)
        records.append(record)
    (backup / "media-manifest.json").write_text(
        json.dumps(records, indent=2) + "\n", encoding="utf-8"
    )
    return backup


def apply() -> int:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before installing metadata")
    if not GAMELIST.is_file():
        raise UserError(f"Missing PS2 gamelist: {GAMELIST}")
    for filename in GAMES:
        if not (ROMS / filename).is_file():
            raise UserError(f"Missing expected PS2 image: {ROMS / filename}")
    for media_type, filename in MEDIA_FILES:
        if not (STAGING / media_type / filename).is_file():
            raise UserError(f"Missing staged media: {STAGING / media_type / filename}")

    backup = new_backup()
    tree = ET.parse(GAMELIST)
    root = tree.getroot()
    for filename, fields in GAMES.items():
        entry = find_entry(root, filename)
        if entry is None:
            entry = ET.SubElement(root, "game")
            ET.SubElement(entry, "path").text = f"./{filename}"
        for field, value in fields.items():
            set_field(entry, field, value)
    write_gamelist(tree)

    for media_type, filename in MEDIA_FILES:
        source = STAGING / media_type / filename
        destination = MEDIA / media_type / filename
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(f".{destination.name}.ps2-spider-man.tmp")
        shutil.copy2(source, temporary)
        os.replace(temporary, destination)

    print(f"Backup: {backup}")
    print("Installed metadata and media for 2 PS2 Spider-Man games")
    return 0


def status() -> int:
    print(f"ES-DE running: {'yes' if esde_running() else 'no'}")
    if not GAMELIST.is_file():
        print(f"Missing PS2 gamelist: {GAMELIST}")
        return 1
    root = ET.parse(GAMELIST).getroot()
    issues = 0
    for filename, expected in GAMES.items():
        entry = find_entry(root, filename)
        valid = entry is not None and all(
            (entry.findtext(field) or "").strip() == value
            for field, value in expected.items()
        )
        rom_present = (ROMS / filename).is_file()
        print(f"{filename}: metadata={'valid' if valid else 'missing or different'}, rom={'present' if rom_present else 'missing'}")
        issues += not valid
        issues += not rom_present
    for media_type, filename in sorted(MEDIA_FILES):
        present = (MEDIA / media_type / filename).is_file()
        print(f"{media_type}/{filename}: {'present' if present else 'missing'}")
        issues += not present
    print(f"Validation issues: {issues}")
    return 1 if issues else 0


def rollback(value: str) -> int:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before rolling back")
    backup = Path(value).expanduser().resolve()
    try:
        backup.relative_to(BACKUPS.resolve())
    except ValueError as exc:
        raise UserError(f"Rollback path must be below {BACKUPS}") from exc
    manifest = backup / "media-manifest.json"
    saved_gamelist = backup / "gamelist.xml"
    if not manifest.is_file() or not saved_gamelist.is_file():
        raise UserError(f"Invalid backup: {backup}")

    safety = new_backup()
    shutil.copy2(saved_gamelist, GAMELIST)
    for record in json.loads(manifest.read_text(encoding="utf-8")):
        destination = MEDIA / record["media_type"] / record["filename"]
        saved = backup / "media" / record["media_type"] / record["filename"]
        if record["existed"]:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(saved, destination)
        elif destination.is_file():
            destination.unlink()
    print(f"Restored: {backup}")
    print(f"Pre-rollback safety backup: {safety}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("status")
    subparsers.add_parser("apply")
    rollback_parser = subparsers.add_parser("rollback")
    rollback_parser.add_argument("backup")
    args = parser.parse_args()
    if args.command == "status":
        return status()
    if args.command == "apply":
        return apply()
    return rollback(args.backup)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ET.ParseError, UserError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
