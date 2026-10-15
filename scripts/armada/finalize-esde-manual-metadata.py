#!/usr/bin/env python3
"""Install verified manual ES-DE metadata/media for local scrape exceptions."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET


HOME = Path.home()
ESDE = HOME / "ES-DE"
ROMS = HOME / "ROMs"
GAMELISTS = ESDE / "gamelists"
MEDIA = ESDE / "downloaded_media"
STAGING = HOME / "retroid-pocket-tools" / "manual-metadata-media"
BACKUPS = HOME / "retroid-pocket-backups"

DUSTLINE_DESCRIPTION = (
    "An original Game Boy Advance driving and combat RPG prototype. Dustline "
    "combines momentum-heavy arcade handling, controlled slides, procedural "
    "wastelands, roaming enemy drivers, and outposts offering contracts, "
    "garages, races, and vehicle setups."
)

PRINCE_DESCRIPTION = (
    "The Prince has one hour to escape the dungeon, defeat Jaffar's guards, "
    "and rescue the Sultan's daughter. This Super Nintendo adaptation expands "
    "the cinematic platforming original with redesigned stages, deadly traps, "
    "sword fights, and fluid rotoscoped animation."
)

CAVE_STORY_DESCRIPTION = (
    "A PSP homebrew port of Cave Story, the story-driven action-platform "
    "adventure created by Daisuke Amaya. Explore a mysterious floating "
    "island, meet its inhabitants, and uncover the events threatening them."
)

OPENTYRIAN_DESCRIPTION = (
    "A PSP port of OpenTyrian, the open-source implementation of the classic "
    "vertical scrolling shooter Tyrian. Fly through story-driven missions, "
    "upgrade the ship, and combine weapons and equipment between stages."
)

METADATA = {
    ("gba", "dustline.gba"): {
        "name": "Dustline",
        "desc": DUSTLINE_DESCRIPTION,
        "developer": "abhuva",
        "publisher": "abhuva",
        "genre": "Racing / Role-Playing",
        "players": "1",
        "nomultiscrape": "true",
    },
    ("snes", "Prince of Persia.smc"): {
        "name": "Prince of Persia",
        "desc": PRINCE_DESCRIPTION,
        "developer": "Arsys Software",
        "publisher": "Konami",
        "genre": "Action / Platform",
        "players": "1",
        "nomultiscrape": "true",
    },
    ("gba", "dustline-engine-lab.gba"): {
        "name": "Dustline Engine Lab",
        "desc": (
            "Standalone Dustline development ROM for auditioning generated "
            "engine audio and comparing vehicle sound profiles on real Game "
            "Boy Advance hardware and emulators."
        ),
        "developer": "abhuva",
        "publisher": "abhuva",
        "genre": "Racing / Development",
        "players": "1",
        "nomultiscrape": "true",
    },
    ("psp", "Cave Story/EBOOT.PBP"): {
        "name": "Cave Story",
        "desc": CAVE_STORY_DESCRIPTION,
        "developer": "Daisuke Amaya (original game)",
        "genre": "Action / Adventure / Platformer",
        "players": "1",
        "image": "../../downloaded_media/psp/covers/Cave Story.png",
        "miximage": "../../downloaded_media/psp/miximages/Cave Story.png",
        "screenshot": "../../downloaded_media/psp/screenshots/Cave Story.png",
        "marquee": "../../downloaded_media/psp/marquees/Cave Story.png",
        "nomultiscrape": "true",
    },
    ("psp", "OpenTyrian/EBOOT.PBP"): {
        "name": "OpenTyrian",
        "desc": OPENTYRIAN_DESCRIPTION,
        "genre": "Shooter / Shoot 'em Up",
        "image": "../../downloaded_media/psp/covers/OpenTyrian.png",
        "miximage": "../../downloaded_media/psp/miximages/OpenTyrian.png",
        "screenshot": "../../downloaded_media/psp/screenshots/OpenTyrian.png",
        "marquee": "../../downloaded_media/psp/marquees/OpenTyrian.png",
        "nomultiscrape": "true",
    },
}

REMOVE_FIELDS = {
    ("gba", "dustline-engine-lab.gba"): ("hidden", "nogamecount", "hidemetadata"),
}

MEDIA_FILES = {
    ("gba", "covers", "dustline.png"): "dustline-key-art.png",
    ("gba", "miximages", "dustline.png"): "dustline-key-art.png",
    ("gba", "screenshots", "dustline.png"): "dustline-screenshot.png",
    ("gba", "screenshots", "dustline-engine-lab.png"): "engine-lab-screenshot.png",
    ("snes", "covers", "Prince of Persia.jpg"): "prince-cover.jpg",
    ("snes", "miximages", "Prince of Persia.jpg"): "prince-cover.jpg",
    ("snes", "marquees", "Prince of Persia.png"): "prince-logo.png",
    ("snes", "screenshots", "Prince of Persia.png"): "prince-screenshot.png",
}

# The two PSP homebrew packages carry their own project artwork in standard
# PBP sections. Reuse those local assets rather than assigning scraper results
# from an unrelated game with a similar name.
PBP_MEDIA_FILES = {
    ("psp", "covers", "Cave Story.png"): ("Cave Story/EBOOT.PBP", "PIC1.PNG"),
    ("psp", "miximages", "Cave Story.png"): ("Cave Story/EBOOT.PBP", "PIC1.PNG"),
    ("psp", "screenshots", "Cave Story.png"): ("Cave Story/EBOOT.PBP", "PIC1.PNG"),
    ("psp", "marquees", "Cave Story.png"): ("Cave Story/EBOOT.PBP", "ICON0.PNG"),
    ("psp", "covers", "OpenTyrian.png"): ("OpenTyrian/EBOOT.PBP", "PIC1.PNG"),
    ("psp", "miximages", "OpenTyrian.png"): ("OpenTyrian/EBOOT.PBP", "PIC1.PNG"),
    ("psp", "screenshots", "OpenTyrian.png"): ("OpenTyrian/EBOOT.PBP", "PIC1.PNG"),
    ("psp", "marquees", "OpenTyrian.png"): ("OpenTyrian/EBOOT.PBP", "ICON0.PNG"),
}

PBP_SECTIONS = (
    "PARAM.SFO",
    "ICON0.PNG",
    "ICON1.PMF",
    "PIC0.PNG",
    "PIC1.PNG",
    "SND0.AT3",
    "DATA.PSP",
    "DATA.PSAR",
)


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


def normalized_path(value: str) -> str:
    value = value.strip().replace("\\", "/")
    while value.startswith("./"):
        value = value[2:]
    return PurePosixPath(value).as_posix()


def find_entry(root: ET.Element, filename: str) -> ET.Element | None:
    for entry in root.findall("game"):
        raw = entry.findtext("path") or ""
        if normalized_path(raw) == filename:
            return entry
    return None


def set_field(entry: ET.Element, field: str, value: str) -> None:
    node = entry.find(field)
    if node is None:
        node = ET.SubElement(entry, field)
    node.text = value


def write_gamelist(path: Path, tree: ET.ElementTree) -> None:
    mode = path.stat().st_mode
    ET.indent(tree, space="    ")
    temporary = path.with_name(f".{path.name}.manual-metadata.tmp")
    tree.write(temporary, encoding="utf-8", xml_declaration=True)
    os.chmod(temporary, mode)
    os.replace(temporary, path)


def new_backup() -> Path:
    stamp = dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S%z")
    target = BACKUPS / f"esde-manual-metadata-{stamp}"
    target.mkdir(parents=True, mode=0o700)
    (target / "gamelists").mkdir()
    for system in sorted({system for system, _ in METADATA}):
        source = GAMELISTS / system / "gamelist.xml"
        if not source.is_file():
            raise UserError(f"Missing gamelist: {source}")
        destination = target / "gamelists" / system
        destination.mkdir()
        shutil.copy2(source, destination / "gamelist.xml")

    records = []
    media_destinations = set(MEDIA_FILES) | set(PBP_MEDIA_FILES)
    for system, media_type, filename in sorted(media_destinations):
        destination = MEDIA / system / media_type / filename
        relative = destination.relative_to(ESDE).as_posix()
        record = {"path": relative, "existed": destination.is_file()}
        if destination.is_file():
            saved = target / "media" / relative
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(destination, saved)
        records.append(record)
    (target / "media-manifest.json").write_text(
        json.dumps(records, indent=2) + "\n", encoding="utf-8"
    )
    return target


def read_pbp_asset(path: Path, section: str) -> bytes:
    data = path.read_bytes()
    header_size = struct.calcsize("<4sI8I")
    if len(data) < header_size:
        raise UserError(f"Invalid PBP header: {path}")
    magic, _version, *offsets = struct.unpack("<4sI8I", data[:header_size])
    if magic != b"\0PBP":
        raise UserError(f"Invalid PBP magic: {path}")
    index = PBP_SECTIONS.index(section)
    start = offsets[index]
    end = offsets[index + 1] if index + 1 < len(offsets) else len(data)
    if not (header_size <= start < end <= len(data)):
        raise UserError(f"Missing or invalid {section} section in {path}")
    asset = data[start:end]
    if section.endswith(".PNG") and not asset.startswith(b"\x89PNG\r\n\x1a\n"):
        raise UserError(f"PBP section is not a PNG: {path} ({section})")
    return asset


def apply() -> int:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before installing metadata")
    for source_name in MEDIA_FILES.values():
        source = STAGING / source_name
        if not source.is_file():
            raise UserError(f"Missing staged media: {source}")
    for system, filename in METADATA:
        if not (ROMS / system / filename).is_file():
            raise UserError(f"Missing expected ROM: {ROMS / system / filename}")

    backup = new_backup()
    by_system: dict[str, list[tuple[str, dict[str, str]]]] = {}
    for (system, filename), fields in METADATA.items():
        by_system.setdefault(system, []).append((filename, fields))

    for system, records in by_system.items():
        path = GAMELISTS / system / "gamelist.xml"
        tree = ET.parse(path)
        root = tree.getroot()
        for filename, fields in records:
            entry = find_entry(root, filename)
            if entry is None:
                entry = ET.SubElement(root, "game")
                ET.SubElement(entry, "path").text = f"./{filename}"
            for field, value in fields.items():
                set_field(entry, field, value)
            for field in REMOVE_FIELDS.get((system, filename), ()):
                node = entry.find(field)
                if node is not None:
                    entry.remove(node)
        write_gamelist(path, tree)

    for (system, media_type, filename), source_name in MEDIA_FILES.items():
        destination = MEDIA / system / media_type / filename
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(f".{destination.name}.manual-metadata.tmp")
        shutil.copy2(STAGING / source_name, temporary)
        os.replace(temporary, destination)

    for (system, media_type, filename), (rom_name, section) in PBP_MEDIA_FILES.items():
        destination = MEDIA / system / media_type / filename
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(f".{destination.name}.manual-metadata.tmp")
        temporary.write_bytes(read_pbp_asset(ROMS / system / rom_name, section))
        os.replace(temporary, destination)

    print(f"Backup: {backup}")
    print(
        "Installed Dustline, Dustline Engine Lab, Prince of Persia, Cave Story, "
        "and OpenTyrian metadata/media"
    )
    print("Made Dustline Engine Lab visible while retaining multi-scrape protection")
    return 0


def status() -> int:
    print(f"ES-DE running: {'yes' if esde_running() else 'no'}")
    missing = 0
    for system in sorted({system for system, _ in METADATA}):
        path = GAMELISTS / system / "gamelist.xml"
        root = ET.parse(path).getroot()
        for (entry_system, filename), expected in METADATA.items():
            if entry_system != system:
                continue
            entry = find_entry(root, filename)
            valid = entry is not None and all(
                (entry.findtext(field) or "").strip() == value
                for field, value in expected.items()
            )
            valid = valid and all(
                entry.find(field) is None
                for field in REMOVE_FIELDS.get((entry_system, filename), ())
            )
            print(f"{system}/{filename}: {'valid' if valid else 'missing or different'}")
            missing += not valid
    for (system, media_type, filename), _ in MEDIA_FILES.items():
        present = (MEDIA / system / media_type / filename).is_file()
        print(f"{system}/{media_type}/{filename}: {'present' if present else 'missing'}")
        missing += not present
    for (system, media_type, filename), _ in PBP_MEDIA_FILES.items():
        present = (MEDIA / system / media_type / filename).is_file()
        print(f"{system}/{media_type}/{filename}: {'present' if present else 'missing'}")
        missing += not present
    print(f"Validation issues: {missing}")
    return 1 if missing else 0


def rollback(value: str) -> int:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before rolling back")
    backup = Path(value).expanduser().resolve()
    allowed = BACKUPS.resolve()
    if allowed not in backup.parents:
        raise UserError(f"Rollback path must be below {allowed}")
    manifest_path = backup / "media-manifest.json"
    if not manifest_path.is_file():
        raise UserError(f"Missing backup manifest: {manifest_path}")

    safety = new_backup()
    for source in (backup / "gamelists").glob("*/gamelist.xml"):
        destination = GAMELISTS / source.parent.name / "gamelist.xml"
        shutil.copy2(source, destination)
    records = json.loads(manifest_path.read_text(encoding="utf-8"))
    for record in records:
        destination = ESDE / record["path"]
        saved = backup / "media" / record["path"]
        if record["existed"]:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(saved, destination)
        elif destination.is_file():
            destination.unlink()
    print(f"Restored: {backup}")
    print(f"Pre-rollback safety backup: {safety}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    sub.add_parser("apply")
    rollback_parser = sub.add_parser("rollback")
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
