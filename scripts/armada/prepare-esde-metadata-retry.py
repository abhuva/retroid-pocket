#!/usr/bin/env python3
"""Prepare clean ES-DE search names for the first scrape's skipped entries."""

from __future__ import annotations

import argparse
import datetime as dt
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET


HOME = Path.home()
ESDE = HOME / "ES-DE"
ROMS = HOME / "ROMs"
GAMELISTS = ESDE / "gamelists"
BACKUPS = HOME / "retroid-pocket-backups"

# These are metadata search aliases only. The ROM filenames are deliberately
# left unchanged so emulator paths and verified library hashes stay intact.
SEARCH_NAMES = {
    ("gba", "dustline-engine-lab.gba"): "Engine Lab",
    ("gba", "dustline.gba"): "Dustline",
    (
        "psp",
        "0129 - Colin McRae Rally 2005 Plus (Europe) (En,Fr,De,Es,It) (v1.02).iso",
    ): "Colin McRae Rally 2005 Plus",
    (
        "psp",
        "Grand_Theft_Auto_Chinatown_Wars_USA_PSP-NRP.iso",
    ): "Grand Theft Auto: Chinatown Wars",
    (
        "psp",
        "Grand_Theft_Auto_Liberty_City_Stories_v3_EUR_PSP-Googlecus.iso",
    ): "Grand Theft Auto: Liberty City Stories",
    (
        "psp",
        "Monster_Hunter_Freedom_Unite_USA_PSP-BAHAMUT.iso",
    ): "Monster Hunter Freedom Unite",
    (
        "psp",
        "Tomb.Raider.Anniversary.EUR.MULTI5.PSP.iso",
    ): "Tomb Raider: Anniversary",
    ("psp", "flOw_USA_PROPER_PSN_PSP-PLAYASiA.iso"): "flOw",
    ("snes", "Prince of Persia.smc"): "Prince of Persia",
    (
        "snes",
        "Super Donkey Kong 3 (V1.0) (J).smc",
    ): "Donkey Kong Country 3: Dixie Kong's Double Trouble!",
}

STALE_PATHS = {
    ("ps2", "rp6-ps2-trial.iso"),
    ("psp", "rp6-psp-trial.iso"),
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


def load_gamelist(system: str) -> tuple[Path, ET.ElementTree, ET.Element]:
    path = GAMELISTS / system / "gamelist.xml"
    if not path.is_file():
        raise UserError(f"Missing gamelist: {path}")
    tree = ET.parse(path)
    return path, tree, tree.getroot()


def entries_by_path(root: ET.Element) -> dict[str, ET.Element]:
    result = {}
    for entry in root.findall("game"):
        path = entry.findtext("path") or ""
        if path.strip():
            result[normalized_path(path)] = entry
    return result


def backup_gamelists() -> Path:
    stamp = dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S%z")
    target = BACKUPS / f"esde-metadata-retry-{stamp}"
    target.mkdir(parents=True, mode=0o700)
    shutil.copytree(GAMELISTS, target / "gamelists")
    return target


def write_gamelist(path: Path, tree: ET.ElementTree) -> None:
    mode = path.stat().st_mode
    ET.indent(tree, space="    ")
    temporary = path.with_name(f".{path.name}.metadata-retry.tmp")
    tree.write(temporary, encoding="utf-8", xml_declaration=True)
    os.chmod(temporary, mode)
    os.replace(temporary, path)


def status() -> int:
    print(f"ES-DE running: {'yes' if esde_running() else 'no'}")
    cached = {}
    missing = 0
    for (system, filename), title in SEARCH_NAMES.items():
        if system not in cached:
            _, _, root = load_gamelist(system)
            cached[system] = entries_by_path(root)
        entry = cached[system].get(filename)
        if entry is None:
            state = "no gamelist entry"
            missing += 1
        else:
            current = (entry.findtext("name") or "").strip()
            description = bool((entry.findtext("desc") or "").strip())
            state = f"name={current!r}, description={'yes' if description else 'no'}"
            if current != title or not description:
                missing += 1
        print(f"{system}/{filename}: {state}")
    print(f"Entries still needing metadata: {missing}")
    return 0


def apply() -> int:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before preparing the retry")
    backup = backup_gamelists()
    systems = sorted({system for system, _ in SEARCH_NAMES} | {s for s, _ in STALE_PATHS})
    removed = 0
    updated = 0
    for system in systems:
        path, tree, root = load_gamelist(system)
        entries = entries_by_path(root)
        changed = False

        for stale_system, stale_name in STALE_PATHS:
            if stale_system != system:
                continue
            entry = entries.get(stale_name)
            if entry is not None and not (ROMS / system / stale_name).is_file():
                root.remove(entry)
                entries.pop(stale_name)
                removed += 1
                changed = True

        for (alias_system, filename), title in SEARCH_NAMES.items():
            if alias_system != system:
                continue
            rom = ROMS / system / filename
            if not rom.is_file():
                raise UserError(f"Expected ROM is missing: {rom}")
            entry = entries.get(filename)
            if entry is None:
                entry = ET.SubElement(root, "game")
                ET.SubElement(entry, "path").text = f"./{filename}"
                entries[filename] = entry
                changed = True
            name = entry.find("name")
            if name is None:
                name = ET.SubElement(entry, "name")
            if name.text != title:
                name.text = title
                changed = True
            updated += 1

        if changed:
            write_gamelist(path, tree)

    print(f"Backup: {backup}")
    print(f"Prepared search names: {updated}")
    print(f"Removed stale trial entries: {removed}")
    return 0


def rollback(value: str) -> int:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before rolling back")
    backup = Path(value).expanduser().resolve()
    allowed = BACKUPS.resolve()
    if allowed not in backup.parents:
        raise UserError(f"Rollback path must be below {allowed}")
    source = backup / "gamelists"
    if not source.is_dir():
        raise UserError(f"Backup has no gamelists directory: {source}")
    safety = backup_gamelists()
    shutil.rmtree(GAMELISTS)
    shutil.copytree(source, GAMELISTS)
    print(f"Restored: {source}")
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
    except (OSError, ET.ParseError, UserError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
