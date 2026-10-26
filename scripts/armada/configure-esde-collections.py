#!/usr/bin/env python3
"""Apply and validate the owner's manual ES-DE collection manifest.

The manifest is edited and previewed by the local Library Inspector. This
device-side helper remains useful for status, explicit apply, and rollback.
It contains no title or genre classification rules.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


HOME = Path.home()
ESDE = HOME / "ES-DE"
SETTINGS = ESDE / "settings" / "es_settings.xml"
COLLECTIONS = ESDE / "collections"
ROMS = HOME / "ROMs"
BACKUPS = HOME / "retroid-pocket-backups"
MANIFEST = Path(__file__).with_name("esde-collections.json")
SCHEMA_VERSION = 1

SYSTEM_EXTENSIONS = {
    "gb": {".gb", ".zip", ".7z"},
    "gba": {".gba", ".zip", ".7z"},
    "gbc": {".gbc", ".zip", ".7z"},
    "megadrive": {".bin", ".gen", ".md", ".smd", ".zip", ".7z"},
    "n64": {".n64", ".v64", ".z64", ".zip", ".7z"},
    "nes": {".nes", ".zip", ".7z"},
    "ps2": {".bin", ".chd", ".cso", ".dump", ".gz", ".ima", ".img", ".iso", ".mdf", ".nrg"},
    "ps3": {".iso"},
    "psp": {".chd", ".cso", ".iso", ".pbp"},
    "psx": {".7z", ".ccd", ".chd", ".cue", ".m3u", ".pbp"},
    "snes": {".sfc", ".smc", ".zip", ".7z"},
    "steam": {".desktop"},
    "tools": {".bluetooth", ".miracast"},
}
IGNORED_NAMES = {"gamelist.xml", "systeminfo.txt", "metadata.txt"}
IGNORED_SUFFIXES = {".tmp", ".part"}
COLLECTION_NAME_PATTERN = re.compile(r"^[^,/\\\x00-\x1f]{1,64}$")
COLLECTION_KEY_PATTERN = re.compile(r"^[0-9a-f]{64}$")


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


def ensure_ready_for_write() -> None:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before applying or rolling back")
    if not SETTINGS.is_file():
        raise UserError(f"Missing ES-DE settings file: {SETTINGS}")
    if not ROMS.is_dir():
        raise UserError(f"Missing ROM directory: {ROMS}")


def parse_m3u(m3u: Path) -> set[Path]:
    references: set[Path] = set()
    try:
        lines = m3u.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError as exc:
        raise UserError(f"Could not read playlist {m3u}: {exc}") from exc
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        resolved = (m3u.parent / line).resolve()
        try:
            resolved.relative_to(ROMS.resolve())
        except ValueError as exc:
            raise UserError(f"Playlist points outside the ROM tree: {m3u}") from exc
        references.add(resolved)
    return references


def logical_roms() -> list[Path]:
    """Return one launchable logical path per installed game or utility."""
    physical = sorted(
        path
        for path in ROMS.rglob("*")
        if path.is_file()
        and path.name not in IGNORED_NAMES
        and path.suffix.lower() not in IGNORED_SUFFIXES
        and path.relative_to(ROMS).parts[0].lower() in SYSTEM_EXTENSIONS
        and path.suffix.lower() in SYSTEM_EXTENSIONS[path.relative_to(ROMS).parts[0].lower()]
    )
    playlists = [path for path in physical if path.suffix.lower() == ".m3u"]
    referenced: set[Path] = set()
    for playlist in playlists:
        referenced.update(parse_m3u(playlist))

    logical = []
    for path in physical:
        suffix = path.suffix.lower()
        system = path.relative_to(ROMS).parts[0].lower()
        if suffix == ".bin" and system == "psx":
            continue
        if suffix == ".cue":
            resolved = path.resolve()
            if resolved in referenced:
                continue
            if any(
                playlist.parent == path.parent
                and path.stem.casefold().startswith(playlist.stem.casefold())
                for playlist in playlists
            ):
                continue
        logical.append(path)
    return logical


def collection_key(relative: str) -> str:
    return hashlib.sha256(relative.casefold().encode("utf-8")).hexdigest()


def load_manifest() -> dict:
    if not MANIFEST.is_file():
        raise UserError(f"Manual collection manifest is missing: {MANIFEST}")
    try:
        payload = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise UserError(f"Could not read manual collection manifest: {exc}") from exc
    if payload.get("schemaVersion") != SCHEMA_VERSION or payload.get("seedFromDevice") is True:
        raise UserError("Manual collection manifest has not been initialized by the local inspector")
    raw_collections = payload.get("collections")
    if not isinstance(raw_collections, list):
        raise UserError("Manual collection manifest has no collection list")
    normalized = []
    names = set()
    for raw in raw_collections:
        if not isinstance(raw, dict):
            raise UserError("Invalid collection definition")
        name = raw.get("name")
        keys = raw.get("games")
        if (
            not isinstance(name, str)
            or name != name.strip()
            or not COLLECTION_NAME_PATTERN.fullmatch(name)
            or name.casefold() in names
        ):
            raise UserError("Collection names must be unique, trimmed, and contain no comma or slash")
        if not isinstance(keys, list):
            raise UserError(f"Collection has no game list: {name}")
        seen = set()
        for key in keys:
            if not isinstance(key, str) or not COLLECTION_KEY_PATTERN.fullmatch(key) or key in seen:
                raise UserError(f"Collection has an invalid or duplicate game key: {name}")
            seen.add(key)
        names.add(name.casefold())
        normalized.append({"name": name, "games": sorted(keys)})
    return {"schemaVersion": SCHEMA_VERSION, "collections": normalized}


def resolve_manifest(manifest: dict) -> list[tuple[str, list[Path]]]:
    index: dict[str, Path] = {}
    for path in logical_roms():
        relative = path.relative_to(ROMS).as_posix()
        key = collection_key(relative)
        if key in index:
            raise UserError("A manual game key collision was detected")
        index[key] = path
    unresolved = {
        key
        for collection in manifest["collections"]
        for key in collection["games"]
        if key not in index
    }
    if unresolved:
        raise UserError(f"Manual manifest contains {len(unresolved)} unresolved membership(s)")
    return [
        (collection["name"], [index[key] for key in collection["games"]])
        for collection in manifest["collections"]
    ]


def collection_line(path: Path) -> str:
    return f"%ROMPATH%/{path.relative_to(ROMS).as_posix()}"


def required_settings(groups: list[tuple[str, list[Path]]]) -> dict[str, tuple[str, str]]:
    return {
        "CollectionSystemsAuto": ("string", "favorites,recent"),
        "CollectionCustomGrouping": ("string", "never"),
        "CollectionSystemsCustom": ("string", ",".join(name for name, _ in groups)),
        "CollectionOnlySystemView": ("bool", "true"),
        "FavFirstCustom": ("bool", "true"),
        "DefaultSortOrder": ("string", "name, ascending"),
    }


def update_setting(text: str, kind: str, name: str, value: str) -> str:
    pattern = re.compile(
        rf'^(?P<indent>\s*)<{re.escape(kind)}\s+name="{re.escape(name)}"\s+value="[^"]*"\s*/>\s*$',
        re.MULTILINE,
    )
    replacement = rf'\g<indent><{kind} name="{name}" value="{html.escape(value, quote=True)}" />'
    updated, count = pattern.subn(replacement, text)
    if count > 1:
        raise UserError(f"Setting {name} occurs more than once")
    if count == 1:
        return updated
    suffix = "" if text.endswith("\n") else "\n"
    return text + suffix + f'<{kind} name="{name}" value="{html.escape(value, quote=True)}" />\n'


def setting_value(text: str, kind: str, name: str) -> str | None:
    match = re.search(
        rf'^\s*<{re.escape(kind)}\s+name="{re.escape(name)}"\s+value="([^"]*)"\s*/>\s*$',
        text,
        re.MULTILINE,
    )
    return html.unescape(match.group(1)) if match else None


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".rp6-new")
    temporary.write_text(content, encoding="utf-8")
    os.replace(temporary, path)


def make_backup(prefix: str = "esde-collections") -> Path:
    stamp = dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S%z")
    backup = BACKUPS / f"{prefix}-{stamp}"
    backup.mkdir(parents=True, exist_ok=False)
    shutil.copy2(SETTINGS, backup / "es_settings.xml")
    if COLLECTIONS.exists():
        shutil.copytree(COLLECTIONS, backup / "collections")
    if MANIFEST.is_file():
        shutil.copy2(MANIFEST, backup / "esde-collections.json")
    else:
        (backup / "manifest-was-absent").touch()
    (backup / "README.txt").write_text(
        "Backup made before changing manual ES-DE collections.\n"
        "Restore with configure-esde-collections.py rollback <this-directory>.\n",
        encoding="utf-8",
    )
    return backup


def validate_installed(groups: list[tuple[str, list[Path]]]) -> tuple[bool, list[str]]:
    problems = []
    if not SETTINGS.is_file():
        return False, ["settings file is missing"]
    settings_text = SETTINGS.read_text(encoding="utf-8", errors="replace")
    for name, (kind, expected) in required_settings(groups).items():
        if setting_value(settings_text, kind, name) != expected:
            problems.append(f"setting {name} is not configured as expected")
    expected_files = set()
    for name, paths in groups:
        config = COLLECTIONS / f"custom-{name}.cfg"
        expected_files.add(config.name)
        if not config.is_file():
            problems.append(f"collection file is missing: {name}")
            continue
        actual = [line.strip() for line in config.read_text(encoding="utf-8", errors="replace").splitlines() if line.strip()]
        expected = [collection_line(path) for path in paths]
        if actual != expected:
            problems.append(f"collection contents differ from the manual manifest: {name}")
    for config in COLLECTIONS.glob("custom-*.cfg") if COLLECTIONS.is_dir() else []:
        if config.name not in expected_files:
            problems.append(f"unmanaged collection file is present: {config.stem.removeprefix('custom-')}")
    return not problems, problems


def print_counts(groups: list[tuple[str, list[Path]]]) -> None:
    unique = set()
    memberships = 0
    for name, paths in groups:
        print(f"{name}: {len(paths)}")
        unique.update(paths)
        memberships += len(paths)
    print(f"Collections: {len(groups)}")
    print(f"Logical entries represented: {len(unique)}")
    print(f"Collection memberships: {memberships}")


def command_status() -> None:
    require_armada()
    manifest = load_manifest()
    groups = resolve_manifest(manifest)
    print(f"ES-DE running: {'yes' if esde_running() else 'no'}")
    print(f"Manual manifest: {MANIFEST}")
    print_counts(groups)
    valid, problems = validate_installed(groups)
    print(f"Installed configuration valid: {'yes' if valid else 'no'}")
    for problem in problems:
        print(f"Problem: {problem}")


def command_apply() -> None:
    ensure_ready_for_write()
    manifest = load_manifest()
    groups = resolve_manifest(manifest)
    backup = make_backup()
    settings_text = SETTINGS.read_text(encoding="utf-8", errors="strict")
    for name, (kind, value) in required_settings(groups).items():
        settings_text = update_setting(settings_text, kind, name, value)
    atomic_write(SETTINGS, settings_text)
    COLLECTIONS.mkdir(parents=True, exist_ok=True)
    expected = set()
    for name, paths in groups:
        target = COLLECTIONS / f"custom-{name}.cfg"
        expected.add(target.name)
        atomic_write(target, "".join(f"{collection_line(path)}\n" for path in paths))
    for old in COLLECTIONS.glob("custom-*.cfg"):
        if old.name not in expected:
            old.unlink()
    valid, problems = validate_installed(groups)
    if not valid:
        raise UserError("Applied collections failed validation: " + "; ".join(problems))
    print_counts(groups)
    print(f"Backup: {backup}")


def validate_backup(value: str) -> Path:
    backup = Path(value).expanduser().resolve()
    try:
        backup.relative_to(BACKUPS.resolve())
    except ValueError as exc:
        raise UserError(f"Backup must be inside {BACKUPS}") from exc
    if not backup.is_dir() or not (backup / "es_settings.xml").is_file():
        raise UserError(f"Not a valid collection backup: {backup}")
    return backup


def command_rollback(value: str) -> None:
    ensure_ready_for_write()
    backup = validate_backup(value)
    safety = make_backup("esde-collections-pre-rollback")
    shutil.copy2(backup / "es_settings.xml", SETTINGS)
    if COLLECTIONS.exists():
        shutil.rmtree(COLLECTIONS)
    if (backup / "collections").is_dir():
        shutil.copytree(backup / "collections", COLLECTIONS)
    if (backup / "esde-collections.json").is_file():
        shutil.copy2(backup / "esde-collections.json", MANIFEST)
    elif (backup / "manifest-was-absent").is_file() and MANIFEST.exists():
        MANIFEST.unlink()
    print(f"Restored: {backup}")
    print(f"Pre-rollback safety backup: {safety}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="validate the installed collections against the manual manifest")
    commands.add_parser("apply", help="back up and apply the manual collection manifest")
    rollback = commands.add_parser("rollback", help="restore a prior collection backup")
    rollback.add_argument("backup")
    args = parser.parse_args()
    try:
        if args.command == "status":
            command_status()
        elif args.command == "apply":
            command_apply()
        else:
            command_rollback(args.backup)
    except UserError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
