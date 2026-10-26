#!/usr/bin/env python3
"""Local ES-DE inspector and guarded Armada deployment manager."""

from __future__ import annotations

import argparse
import base64
from dataclasses import dataclass
import datetime as dt
import hashlib
import io
import json
import mimetypes
from pathlib import Path, PurePosixPath
import re
import secrets
import shutil
import subprocess
import sys
import tarfile
import threading
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
import webbrowser


ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".cache"
CATALOG_CACHE = CACHE / "catalog.json"
MEDIA_CACHE = CACHE / "media"
LIBRARY_CACHE = CACHE / "library-index.json"
SNAPSHOT_SCHEMA_VERSION = 2
LIBRARY_SCHEMA_VERSION = 1
MEDIA_BATCH_BYTES = 24 * 1024 * 1024
MEDIA_BATCH_FILES = 40
ROM_SCANNER = ROOT.parent.parent / "scripts" / "armada" / "configure-esde-collections.py"
COLLECTIONS_MANIFEST = ROOT.parent.parent / "scripts" / "armada" / "esde-collections.json"
COLLECTIONS_SCHEMA_VERSION = 1
ALLOWED_MEDIA_ROOT = PurePosixPath("ES-DE/downloaded_media")
DEFAULT_CANONICAL_ROOT = Path(r"D:\ROMS")
INBOX_ROOT = ROOT.parent.parent / "ROMs" / "_inbox" / "from-armada"
REMOTE_ROM_ROOT = PurePosixPath("/var/home/armada/ROMs")
MANAGED_SYSTEMS = frozenset({"gb", "gba", "gbc", "megadrive", "n64", "nes", "ps2", "ps3", "psp", "psx", "snes"})
STABLE_TRANSFER_SYSTEMS = frozenset({"gb", "gba", "gbc", "megadrive", "n64", "nes", "snes"})
COLLECTION_NAME_PATTERN = re.compile(r"^[^,/\\\x00-\x1f]{1,64}$")
COLLECTION_KEY_PATTERN = re.compile(r"^[0-9a-f]{64}$")


def collection_key(path: str) -> str:
    """Return a stable, non-revealing identifier for a logical game path."""
    return hashlib.sha256(path.casefold().encode("utf-8")).hexdigest()


REMOTE_EXPORTER = r'''
from __future__ import annotations

import datetime as dt
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import xml.etree.ElementTree as ET

home = Path.home()
esde = home / "ES-DE"
gamelists = esde / "gamelists"
collections = esde / "collections"
media_root = esde / "downloaded_media"
rom_root = home / "ROMs"
media_records = {}

# Reuse the exact tracked logical-ROM scanner. This avoids presenting PSX
# playlist components and other deliberately excluded files as real games.
classifier_source = base64.b64decode("__CLASSIFIER_B64__")
classifier_scope = {"__name__": "rp6_collection_classifier", "__file__": "configure-esde-collections.py"}
exec(compile(classifier_source, "configure-esde-collections.py", "exec"), classifier_scope)
logical_paths = {
    path.relative_to(rom_root).as_posix().casefold(): path.relative_to(rom_root).as_posix()
    for path in classifier_scope["logical_roms"]()
}
rom_records = []
for relative in sorted(logical_paths.values(), key=str.casefold):
    target = rom_root / relative
    stat = target.stat()
    rom_records.append({
        "path": relative,
        "size": stat.st_size,
        "mtimeNs": stat.st_mtime_ns,
    })

model_path = Path("/proc/device-tree/model")
model = model_path.read_bytes().replace(b"\0", b"").decode(errors="replace") if model_path.exists() else ""
if "Retroid Pocket 6" not in model:
    raise SystemExit("Refusing to inspect a device that is not a Retroid Pocket 6")

def text(node, field):
    return (node.findtext(field) or "").strip()

def media_for(system, stem):
    result = {}
    for kind in ("miximages", "covers", "screenshots", "marquees"):
        folder = media_root / system / kind
        matches = sorted(
            path for path in folder.iterdir()
            if folder.is_dir() and path.is_file() and path.stem == stem
        ) if folder.is_dir() else []
        if matches:
            match = matches[0]
            relative = match.relative_to(home).as_posix()
            stat = match.stat()
            media_records[relative] = {
                "path": relative,
                "size": stat.st_size,
                "mtimeNs": stat.st_mtime_ns,
            }
            result[kind] = relative
    return result

games = {}
parse_errors = []
ignored_gamelist_entries = 0
for gamelist in sorted(gamelists.glob("*/gamelist.xml")):
    system = gamelist.parent.name
    try:
        root = ET.parse(gamelist).getroot()
    except (ET.ParseError, OSError) as exc:
        parse_errors.append(f"{system}: {exc}")
        continue
    for node in root.findall("game"):
        raw_path = text(node, "path")
        if not raw_path:
            continue
        filename = raw_path.removeprefix("./")
        key = (PurePosixPath(system) / PurePosixPath(filename)).as_posix()
        if key.casefold() not in logical_paths:
            ignored_gamelist_entries += 1
            continue
        stem = PurePosixPath(filename).stem
        game = {
            "id": key,
            "path": key,
            "filename": PurePosixPath(filename).name,
            "system": system,
            "name": text(node, "name") or stem,
            "description": text(node, "desc"),
            "rating": text(node, "rating"),
            "releaseDate": text(node, "releasedate"),
            "developer": text(node, "developer"),
            "publisher": text(node, "publisher"),
            "genre": text(node, "genre"),
            "players": text(node, "players"),
            "favorite": text(node, "favorite").lower() == "true",
            "playCount": int(text(node, "playcount") or 0),
            "playTime": int(text(node, "playtime") or 0),
            "lastPlayed": text(node, "lastplayed"),
            "categories": [],
            "media": media_for(system, stem),
            "romPresent": (rom_root / system / filename).is_file(),
            "gamelistPresent": True,
        }
        games[key.casefold()] = game

for folded, key in logical_paths.items():
    if folded in games:
        continue
    system, filename = key.split("/", 1)
    stem = PurePosixPath(filename).stem
    games[folded] = {
        "id": key,
        "path": key,
        "filename": PurePosixPath(filename).name,
        "system": system,
        "name": stem,
        "description": "",
        "rating": "",
        "releaseDate": "",
        "developer": "",
        "publisher": "",
        "genre": "",
        "players": "",
        "favorite": False,
        "playCount": 0,
        "playTime": 0,
        "lastPlayed": "",
        "categories": [],
        "media": media_for(system, stem),
        "romPresent": True,
        "gamelistPresent": False,
    }

settings = (esde / "settings" / "es_settings.xml")
settings_text = settings.read_text(encoding="utf-8", errors="replace") if settings.is_file() else ""
order_match = re.search(r'<string\s+name="CollectionSystemsCustom"\s+value="([^"]*)"', settings_text)
configured_order = [value.strip() for value in order_match.group(1).split(",") if value.strip()] if order_match else []

membership_orphans = []
available_categories = []
for config in sorted(collections.glob("custom-*.cfg")):
    category = config.stem.removeprefix("custom-")
    available_categories.append(category)
    for raw in config.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line:
            continue
        prefix = "%ROMPATH%/"
        if not line.startswith(prefix):
            membership_orphans.append({"category": category, "path": line, "reason": "non-portable path"})
            continue
        key = line.removeprefix(prefix).casefold()
        if key in games:
            games[key]["categories"].append(category)
        else:
            membership_orphans.append({"category": category, "path": line.removeprefix(prefix), "reason": "no gamelist entry"})

category_order = [name for name in configured_order if name in available_categories]
category_order.extend(name for name in available_categories if name not in category_order)
category_rank = {name: index for index, name in enumerate(category_order)}
for game in games.values():
    game["categories"].sort(key=lambda name: (category_rank.get(name, 999), name.casefold()))

ordered_games = sorted(games.values(), key=lambda game: (game["name"].casefold(), game["system"], game["path"].casefold()))
category_counts = {name: 0 for name in category_order}
for game in ordered_games:
    for category in game["categories"]:
        category_counts[category] = category_counts.get(category, 0) + 1

missing_metadata = []
missing_media = []
uncategorized = []
missing_roms = []
missing_gamelist_entries = []
for game in ordered_games:
    absent = [field for field in ("description", "developer", "publisher", "genre") if not game[field]]
    if absent:
        missing_metadata.append({"id": game["id"], "fields": absent})
    absent_media = [field for field in ("covers", "screenshots") if field not in game["media"]]
    if absent_media:
        missing_media.append({"id": game["id"], "fields": absent_media})
    if not game["categories"]:
        uncategorized.append(game["id"])
    if not game["romPresent"]:
        missing_roms.append(game["id"])
    if not game["gamelistPresent"]:
        missing_gamelist_entries.append(game["id"])

print(json.dumps({
    "generatedAt": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
    "mediaRevision": hashlib.sha256("\n".join(
        f"{path}:{record['size']}:{record['mtimeNs']}"
        for path, record in sorted(media_records.items())
    ).encode()).hexdigest()[:16],
    "mediaFiles": [media_records[path] for path in sorted(media_records)],
    "romFiles": rom_records,
    "device": {"model": model, "os": "Armada / Fedora 44", "host": __import__("socket").gethostname()},
    "categories": [{"name": name, "count": category_counts.get(name, 0)} for name in category_order],
    "games": ordered_games,
    "diagnostics": {
        "gameCount": len(ordered_games),
        "membershipCount": sum(len(game["categories"]) for game in ordered_games),
        "favoriteCount": sum(1 for game in ordered_games if game["favorite"]),
        "uncategorized": uncategorized,
        "missingMetadata": missing_metadata,
        "missingMedia": missing_media,
        "missingRoms": missing_roms,
        "missingGamelistEntries": missing_gamelist_entries,
        "ignoredGamelistEntries": ignored_gamelist_entries,
        "membershipOrphans": membership_orphans,
        "parseErrors": parse_errors,
    },
}, ensure_ascii=False, separators=(",", ":")))
'''


REMOTE_MEDIA_ARCHIVE = r'''
import base64
import json
from pathlib import Path, PurePosixPath
import sys
import tarfile

allowed = PurePosixPath("ES-DE/downloaded_media")
records = json.loads(base64.b64decode(sys.argv[1]).decode("utf-8"))
with tarfile.open(fileobj=sys.stdout.buffer, mode="w|") as archive:
    for index, record in enumerate(records):
        value = record["path"]
        relative = PurePosixPath(value)
        if relative.is_absolute() or ".." in relative.parts or relative.parts[:2] != allowed.parts:
            raise SystemExit("invalid media path")
        target = Path.home().joinpath(*relative.parts)
        if not target.is_file():
            raise SystemExit(f"media file disappeared during refresh: {value}")
        before = target.stat()
        if before.st_size != record["size"] or before.st_mtime_ns != record["mtimeNs"]:
            raise SystemExit(f"media file changed during refresh: {value}")
        archive.add(target, arcname=str(index), recursive=False)
        after = target.stat()
        if after.st_size != before.st_size or after.st_mtime_ns != before.st_mtime_ns:
            raise SystemExit(f"media file changed during refresh: {value}")
'''


REMOTE_ROM_HASHES = r'''
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys

root = (Path.home() / "ROMs").resolve()
paths = json.loads(base64.b64decode(sys.argv[1]).decode("utf-8"))
result = {}
for value in paths:
    relative = PurePosixPath(value)
    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
        raise SystemExit("invalid ROM path")
    target = (root / Path(*relative.parts)).resolve()
    target.relative_to(root)
    if not target.is_file():
        raise SystemExit(f"ROM file disappeared during comparison: {value}")
    digest = hashlib.sha256()
    with target.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(block)
    result[value] = digest.hexdigest()
print(json.dumps(result, separators=(",", ":")))
'''


REMOTE_ROM_PREPARE_UPLOAD = r'''
import base64
import json
from pathlib import Path, PurePosixPath
import shutil
import sys

root = (Path.home() / "ROMs").resolve()
payload = json.loads(base64.b64decode(sys.argv[1]))
relative = PurePosixPath(payload["path"])
if relative.is_absolute() or ".." in relative.parts or not relative.parts:
    raise SystemExit("invalid ROM path")
target = (root / Path(*relative.parts)).resolve()
target.relative_to(root)
if target.exists():
    raise SystemExit("destination already exists")
if shutil.disk_usage(root).free < int(payload["size"]) + 64 * 1024 * 1024:
    raise SystemExit("insufficient free space on Armada")
target.parent.mkdir(parents=True, exist_ok=True)
temporary = target.with_name(target.name + ".rp6-inspector-part")
if temporary.is_file():
    temporary.unlink()
print(target.as_posix())
'''


REMOTE_ROM_REMOVE = r'''
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys

payload = json.loads(base64.b64decode(sys.argv[1]))
root = (Path.home() / "ROMs").resolve()
relative = PurePosixPath(payload["path"])
if relative.is_absolute() or ".." in relative.parts or not relative.parts:
    raise SystemExit("invalid ROM path")
if subprocess.run(["pgrep", "-x", "es-de"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
    raise SystemExit("Exit ES-DE before removing a deployed game")
target = (root / Path(*relative.parts)).resolve()
target.relative_to(root)
if not target.is_file():
    raise SystemExit("deployed game is no longer present")
digest = hashlib.sha256()
with target.open("rb") as stream:
    for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
        digest.update(block)
if digest.hexdigest() != payload["sha256"]:
    raise SystemExit("deployed game changed after comparison")
target.unlink()
print("removed")
'''


REMOTE_COLLECTIONS_PUBLISH = r'''
from __future__ import annotations

import base64
import datetime as dt
import html
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess

payload = json.loads(base64.b64decode("__COLLECTIONS_B64__"))
home = Path.home()
esde = home / "ES-DE"
roms = home / "ROMs"
settings = esde / "settings" / "es_settings.xml"
collections = esde / "collections"
backups = home / "retroid-pocket-backups"

model_path = Path("/proc/device-tree/model")
model = model_path.read_bytes().replace(b"\0", b"").decode(errors="replace") if model_path.exists() else ""
if "Retroid Pocket 6" not in model:
    raise SystemExit("Refusing to publish to a device that is not a Retroid Pocket 6")
if subprocess.run(["pgrep", "-x", "es-de"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
    raise SystemExit("Exit ES-DE before publishing collections")
if not settings.is_file():
    raise SystemExit(f"ES-DE settings file is missing: {settings}")

raw_collections = payload.get("collections")
manual_manifest = payload.get("manifest")
if not isinstance(raw_collections, list):
    raise SystemExit("Invalid collection payload")
if not isinstance(manual_manifest, dict) or manual_manifest.get("schemaVersion") != 1:
    raise SystemExit("Invalid manual manifest payload")

validated = []
seen_names = set()
for raw in raw_collections:
    if not isinstance(raw, dict):
        raise SystemExit("Invalid collection payload")
    name = raw.get("name")
    paths = raw.get("paths")
    if not isinstance(name, str) or not re.fullmatch(r"[^,/\\\x00-\x1f]{1,64}", name):
        raise SystemExit("Invalid collection name")
    if name != name.strip() or name.casefold() in seen_names or not isinstance(paths, list):
        raise SystemExit("Invalid or duplicate collection name")
    seen_names.add(name.casefold())
    normalized = []
    seen_paths = set()
    for value in paths:
        if not isinstance(value, str):
            raise SystemExit("Invalid collection entry")
        relative = PurePosixPath(value)
        if relative.is_absolute() or ".." in relative.parts or len(relative.parts) < 2:
            raise SystemExit("Unsafe collection entry")
        target = (roms / Path(*relative.parts)).resolve()
        try:
            target.relative_to(roms.resolve())
        except ValueError:
            raise SystemExit("Collection entry escaped the ROM root")
        if not target.is_file():
            raise SystemExit("A collection entry is no longer present on Armada")
        folded = value.casefold()
        if folded in seen_paths:
            raise SystemExit("Duplicate collection entry")
        seen_paths.add(folded)
        normalized.append(value)
    validated.append((name, normalized))

stamp = dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S%z")
backup = backups / f"esde-collections-publish-{stamp}"
backup.mkdir(parents=True, exist_ok=False)
shutil.copy2(settings, backup / "es_settings.xml")
if collections.is_dir():
    shutil.copytree(collections, backup / "collections")
installed_manifest = home / "retroid-pocket-tools" / "esde-collections.json"
if installed_manifest.is_file():
    shutil.copy2(installed_manifest, backup / "esde-collections.json")
else:
    (backup / "manifest-was-absent").touch()
(backup / "README.txt").write_text(
    "Backup made before publishing the local manual collection manifest.\n"
    "Restore with configure-esde-collections.py rollback <this-directory>.\n",
    encoding="utf-8",
)

def replace_setting(text, kind, name, value):
    rendered = html.escape(value, quote=True)
    line = f'\t<{kind} name="{name}" value="{rendered}" />'
    pattern = re.compile(rf'^\s*<{re.escape(kind)}\s+name="{re.escape(name)}"\s+value="[^"]*"\s*/>\s*$', re.MULTILINE)
    if pattern.search(text):
        return pattern.sub(line, text, count=1)
    marker = "</settings>"
    if marker in text:
        return text.replace(marker, line + "\n" + marker, 1)
    suffix = "" if text.endswith("\n") else "\n"
    return text + suffix + line + "\n"

settings_text = settings.read_text(encoding="utf-8", errors="strict")
required_settings = (
    ("string", "CollectionSystemsAuto", "favorites,recent"),
    ("string", "CollectionCustomGrouping", "never"),
    ("string", "CollectionSystemsCustom", ",".join(name for name, _ in validated)),
    ("bool", "CollectionOnlySystemView", "true"),
    ("bool", "FavFirstCustom", "true"),
    ("string", "DefaultSortOrder", "name, ascending"),
)
for kind, name, value in required_settings:
    settings_text = replace_setting(settings_text, kind, name, value)

collections.mkdir(parents=True, exist_ok=True)
staged = []
for index, (name, paths) in enumerate(validated):
    target = collections / f"custom-{name}.cfg"
    temporary = collections / f".manual-publish-{index}.new"
    temporary.write_text("".join(f"%ROMPATH%/{path}\n" for path in paths), encoding="utf-8")
    staged.append((temporary, target))

settings_temporary = settings.with_suffix(".xml.manual-publish")
settings_temporary.write_text(settings_text, encoding="utf-8")
settings_temporary.replace(settings)
expected = {target.name for _, target in staged}
for temporary, target in staged:
    temporary.replace(target)
for old in collections.glob("custom-*.cfg"):
    if old.name not in expected:
        old.unlink()

installed_manifest.parent.mkdir(parents=True, exist_ok=True)
manifest_temporary = installed_manifest.with_suffix(".json.manual-publish")
manifest_temporary.write_text(json.dumps(manual_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
manifest_temporary.replace(installed_manifest)

for name, paths in validated:
    target = collections / f"custom-{name}.cfg"
    actual = [line.strip() for line in target.read_text(encoding="utf-8").splitlines() if line.strip()]
    expected_lines = [f"%ROMPATH%/{path}" for path in paths]
    if actual != expected_lines:
        raise SystemExit(f"Published collection failed validation: {name}")
published_settings = settings.read_text(encoding="utf-8", errors="strict")
for kind, name, value in required_settings:
    match = re.search(rf'^\s*<{re.escape(kind)}\s+name="{re.escape(name)}"\s+value="([^"]*)"\s*/>\s*$', published_settings, re.MULTILINE)
    if not match or html.unescape(match.group(1)) != value:
        raise SystemExit(f"Published setting failed validation: {name}")
unexpected = [path.name for path in collections.glob("custom-*.cfg") if path.name not in expected]
if unexpected:
    raise SystemExit("Unexpected custom collection files remain after publishing")

print(json.dumps({
    "backup": str(backup),
    "collections": len(validated),
    "memberships": sum(len(paths) for _, paths in validated),
}, separators=(",", ":")))
'''


class InspectorError(RuntimeError):
    """A safe, user-facing inspector error."""


@dataclass
class InspectorState:
    ssh_target: str
    canonical_root: Path = DEFAULT_CANONICAL_ROOT
    changes_enabled: bool = False
    catalog: dict | None = None
    last_error: str = ""

    def __post_init__(self) -> None:
        self.lock = threading.Lock()
        self.library_lock = threading.Lock()
        self.operation_lock = threading.Lock()
        self.collection_lock = threading.Lock()
        self.session_token = secrets.token_urlsafe(24)
        self.media_manifest: dict[str, dict] = {}
        self.legacy_snapshot = False
        self.mirror_complete = False
        self.last_sync: dict = {}
        self.library_hashes: dict[str, dict[str, dict]] = {"canonical": {}, "armada": {}}
        self.library_comparison: dict | None = None
        self.canonical_root = self.canonical_root.expanduser()
        self.load_cache()
        self.load_library_cache()
        self.ensure_collection_manifest()

    def load_cache(self) -> None:
        if not CATALOG_CACHE.is_file():
            return
        try:
            snapshot = json.loads(CATALOG_CACHE.read_text(encoding="utf-8"))
            if snapshot.get("schemaVersion") == SNAPSHOT_SCHEMA_VERSION:
                self.catalog = snapshot["catalog"]
                self.media_manifest = {
                    record["path"]: record for record in snapshot["mediaFiles"]
                }
                self.mirror_complete = all(
                    self.media_cache_path(record).is_file()
                    and self.media_cache_path(record).stat().st_size == record["size"]
                    for record in self.media_manifest.values()
                )
            else:
                # Version 1 snapshots stored only the browser catalog. Keep
                # serving any old path-keyed media until the first full sync.
                self.catalog = snapshot
                self.legacy_snapshot = True
        except (InspectorError, KeyError, OSError, TypeError, json.JSONDecodeError):
            self.catalog = None
            self.media_manifest = {}

    def load_library_cache(self) -> None:
        if not LIBRARY_CACHE.is_file():
            return
        try:
            payload = json.loads(LIBRARY_CACHE.read_text(encoding="utf-8"))
            if payload.get("schemaVersion") != LIBRARY_SCHEMA_VERSION:
                return
            hashes = payload.get("hashes", {})
            self.library_hashes = {
                "canonical": dict(hashes.get("canonical", {})),
                "armada": dict(hashes.get("armada", {})),
            }
            comparison = payload.get("comparison")
            if isinstance(comparison, dict):
                self.library_comparison = comparison
        except (OSError, TypeError, ValueError, json.JSONDecodeError):
            self.library_hashes = {"canonical": {}, "armada": {}}
            self.library_comparison = None

    @staticmethod
    def normalize_collection_manifest(payload: dict) -> dict:
        if not isinstance(payload, dict) or payload.get("schemaVersion") != COLLECTIONS_SCHEMA_VERSION:
            raise InspectorError("Unsupported manual collection manifest")
        raw_collections = payload.get("collections")
        if not isinstance(raw_collections, list):
            raise InspectorError("Manual collection manifest has no collection list")
        normalized = []
        names = set()
        for raw in raw_collections:
            if not isinstance(raw, dict):
                raise InspectorError("Invalid collection definition")
            name = raw.get("name")
            games = raw.get("games")
            if (
                not isinstance(name, str)
                or name != name.strip()
                or not COLLECTION_NAME_PATTERN.fullmatch(name)
                or name.casefold() in names
            ):
                raise InspectorError("Collection names must be unique, trimmed, and contain no comma or slash")
            if not isinstance(games, list):
                raise InspectorError(f"Collection has no game list: {name}")
            game_keys = []
            seen = set()
            for key in games:
                if not isinstance(key, str) or not COLLECTION_KEY_PATTERN.fullmatch(key) or key in seen:
                    raise InspectorError(f"Collection has an invalid or duplicate game key: {name}")
                seen.add(key)
                game_keys.append(key)
            names.add(name.casefold())
            normalized.append({"name": name, "games": sorted(game_keys)})
        return {"schemaVersion": COLLECTIONS_SCHEMA_VERSION, "collections": normalized}

    def device_collection_manifest(self) -> dict:
        if self.catalog is None:
            return {"schemaVersion": COLLECTIONS_SCHEMA_VERSION, "collections": []}
        names = [
            category.get("name")
            for category in self.catalog.get("categories", [])
            if isinstance(category, dict) and isinstance(category.get("name"), str)
        ]
        membership = {name: [] for name in names}
        for game in self.catalog.get("games", []):
            path = game.get("id") or game.get("path")
            if not isinstance(path, str):
                continue
            key = collection_key(path)
            for name in game.get("categories", []):
                if name in membership:
                    membership[name].append(key)
        return self.normalize_collection_manifest({
            "schemaVersion": COLLECTIONS_SCHEMA_VERSION,
            "collections": [{"name": name, "games": membership[name]} for name in names],
        })

    def write_collection_manifest(self, payload: dict) -> dict:
        normalized = self.normalize_collection_manifest(payload)
        temporary = COLLECTIONS_MANIFEST.with_suffix(".json.new")
        temporary.write_text(json.dumps(normalized, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(COLLECTIONS_MANIFEST)
        return normalized

    def ensure_collection_manifest(self) -> None:
        if COLLECTIONS_MANIFEST.is_file():
            try:
                raw = json.loads(COLLECTIONS_MANIFEST.read_text(encoding="utf-8"))
                if raw.get("seedFromDevice") is not True:
                    self.normalize_collection_manifest(raw)
                return
            except (OSError, TypeError, json.JSONDecodeError, InspectorError) as exc:
                raise InspectorError(f"Could not load the manual collection manifest: {exc}") from exc
        COLLECTIONS_MANIFEST.write_text(
            json.dumps({
                "schemaVersion": COLLECTIONS_SCHEMA_VERSION,
                "seedFromDevice": True,
                "collections": [],
            }, indent=2) + "\n",
            encoding="utf-8",
        )

    def collection_manifest(self) -> dict:
        self.ensure_collection_manifest()
        try:
            payload = json.loads(COLLECTIONS_MANIFEST.read_text(encoding="utf-8"))
            if payload.get("seedFromDevice") is True:
                return self.device_collection_manifest()
            return self.normalize_collection_manifest(payload)
        except (OSError, TypeError, json.JSONDecodeError) as exc:
            raise InspectorError(f"Could not load the manual collection manifest: {exc}") from exc

    def collection_game_index(self) -> dict[str, dict]:
        return {
            collection_key(game["id"]): game
            for game in (self.catalog or {}).get("games", [])
            if isinstance(game.get("id"), str)
        }

    def browser_catalog(self) -> dict:
        if self.catalog is None:
            raise InspectorError(self.last_error or "No snapshot is available")
        result = json.loads(json.dumps(self.catalog))
        result.pop("romFiles", None)
        result["localMirrorComplete"] = self.mirror_complete
        manifest = self.collection_manifest()
        category_order = [item["name"] for item in manifest["collections"]]
        categories_by_key: dict[str, list[str]] = {}
        for item in manifest["collections"]:
            for key in item["games"]:
                categories_by_key.setdefault(key, []).append(item["name"])
        membership_count = 0
        uncategorized = []
        category_counts = {name: 0 for name in category_order}
        for game in result.get("games", []):
            key = collection_key(game["id"])
            game["collectionKey"] = key
            game["categories"] = categories_by_key.get(key, [])
            membership_count += len(game["categories"])
            if not game["categories"]:
                uncategorized.append(game["id"])
            for name in game["categories"]:
                category_counts[name] += 1
        result["categories"] = [
            {"name": name, "count": category_counts[name]} for name in category_order
        ]
        diagnostics = result.setdefault("diagnostics", {})
        diagnostics["membershipCount"] = membership_count
        diagnostics["uncategorized"] = uncategorized
        return result

    def collections_payload(self) -> dict:
        draft = self.collection_manifest()
        device = self.device_collection_manifest()
        game_keys = set(self.collection_game_index())
        unresolved = sorted({
            key
            for item in draft["collections"]
            for key in item["games"]
            if key not in game_keys
        })
        draft_map = {item["name"]: set(item["games"]) for item in draft["collections"]}
        device_map = {item["name"]: set(item["games"]) for item in device["collections"]}
        draft_names = list(draft_map)
        device_names = list(device_map)
        return {
            "schemaVersion": COLLECTIONS_SCHEMA_VERSION,
            "draft": draft,
            "device": device,
            "inSync": draft == device,
            "unresolvedKeys": unresolved,
            "changes": {
                "addedCollections": [name for name in draft_names if name not in device_map],
                "removedCollections": [name for name in device_names if name not in draft_map],
                "changedCollections": [
                    name for name in draft_names
                    if name in device_map and draft_map[name] != device_map[name]
                ],
                "orderChanged": draft_names != device_names,
            },
            "sessionToken": self.session_token,
        }

    def save_collections(self, payload: dict) -> dict:
        with self.collection_lock:
            self.write_collection_manifest(payload)
            return {
                "catalog": self.browser_catalog(),
                "collections": self.collections_payload(),
            }

    def publish_collections(self, confirmed: bool) -> dict:
        if not confirmed:
            raise InspectorError("Collection publishing requires explicit confirmation")
        with self.operation_lock:
            draft = self.collection_manifest()
            index = self.collection_game_index()
            unresolved = sorted({
                key for item in draft["collections"] for key in item["games"] if key not in index
            })
            if unresolved:
                raise InspectorError(
                    f"Remove {len(unresolved)} unresolved collection membership(s) before publishing"
                )
            resolved = {
                "manifest": draft,
                "collections": [
                    {
                        "name": item["name"],
                        "paths": [index[key]["id"] for key in item["games"]],
                    }
                    for item in draft["collections"]
                ]
            }
            encoded = base64.b64encode(
                json.dumps(resolved, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            ).decode("ascii")
            remote = REMOTE_COLLECTIONS_PUBLISH.replace("__COLLECTIONS_B64__", encoded)
            output = self.ssh_python(remote, timeout=90)
            try:
                result = json.loads(output)
            except json.JSONDecodeError as exc:
                raise InspectorError("Armada returned an invalid collection publish result") from exc
            catalog, sync = self.refresh()
            return {
                "message": (
                    f"Published {result['collections']} collections and {result['memberships']} memberships. "
                    f"Backup: {result['backup']}"
                ),
                "backup": result["backup"],
                "catalog": self.browser_catalog(),
                "collections": self.collections_payload(),
                "sync": sync,
            }

    def save_library_cache(self) -> None:
        CACHE.mkdir(parents=True, exist_ok=True)
        payload = {
            "schemaVersion": LIBRARY_SCHEMA_VERSION,
            "hashes": self.library_hashes,
            "comparison": self.library_comparison,
        }
        temporary = LIBRARY_CACHE.with_suffix(".json.new")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(LIBRARY_CACHE)

    @staticmethod
    def _rom_system(relative: str) -> str:
        path = PurePosixPath(relative)
        if path.is_absolute() or ".." in path.parts or len(path.parts) < 2:
            raise InspectorError("Invalid ROM path")
        system = path.parts[0].lower()
        if system not in MANAGED_SYSTEMS:
            raise InspectorError("Unsupported ROM system")
        return system

    @classmethod
    def normalize_rom_manifest(cls, records: list[dict]) -> list[dict]:
        normalized = []
        seen = set()
        for raw in records:
            if not isinstance(raw, dict) or not isinstance(raw.get("path"), str):
                raise InspectorError("The device returned an invalid ROM manifest")
            candidate = PurePosixPath(raw["path"])
            if candidate.is_absolute() or ".." in candidate.parts or len(candidate.parts) < 2:
                raise InspectorError("The device returned an invalid ROM manifest")
            if candidate.parts[0].lower() not in MANAGED_SYSTEMS:
                continue
            system = cls._rom_system(raw["path"])
            try:
                size = int(raw["size"])
                mtime_ns = int(raw["mtimeNs"])
            except (KeyError, TypeError, ValueError) as exc:
                raise InspectorError("The device returned an invalid ROM manifest") from exc
            if size < 0 or mtime_ns < 0 or raw["path"].casefold() in seen:
                raise InspectorError("The device returned an invalid ROM manifest")
            seen.add(raw["path"].casefold())
            normalized.append({
                "path": raw["path"],
                "system": system,
                "size": size,
                "mtimeNs": mtime_ns,
            })
        return normalized

    def canonical_inventory(self) -> list[dict]:
        if not self.canonical_root.is_dir():
            raise InspectorError(f"Canonical library is unavailable: {self.canonical_root}")
        if not ROM_SCANNER.is_file():
            raise InspectorError("The logical-ROM scanner is missing")
        scope = {"__name__": "rp6_local_library_scanner", "__file__": str(ROM_SCANNER)}
        try:
            source = ROM_SCANNER.read_bytes()
            exec(compile(source, str(ROM_SCANNER), "exec"), scope)
            scope["ROMS"] = self.canonical_root
            paths = scope["logical_roms"]()
        except Exception as exc:
            raise InspectorError(f"Could not scan the canonical library: {exc}") from exc
        records = []
        for target in paths:
            relative = target.relative_to(self.canonical_root).as_posix()
            system = self._rom_system(relative)
            stat = target.stat()
            records.append({
                "path": relative,
                "system": system,
                "size": stat.st_size,
                "mtimeNs": stat.st_mtime_ns,
            })
        return sorted(records, key=lambda record: record["path"].casefold())

    @staticmethod
    def hash_local_file(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    def complete_hashes(self, side: str, records: list[dict]) -> list[dict]:
        cached = self.library_hashes.get(side, {})
        current: dict[str, dict] = {}
        missing = []
        for record in records:
            previous = cached.get(record["path"])
            if (
                previous
                and int(previous.get("size", -1)) == record["size"]
                and int(previous.get("mtimeNs", -1)) == record["mtimeNs"]
                and isinstance(previous.get("sha256"), str)
            ):
                digest = previous["sha256"]
            else:
                digest = ""
                missing.append(record)
            current[record["path"]] = {**record, "sha256": digest}

        if side == "canonical":
            root = self.canonical_root.resolve()
            for record in missing:
                relative = PurePosixPath(record["path"])
                target = (root / Path(*relative.parts)).resolve()
                try:
                    target.relative_to(root)
                except ValueError as exc:
                    raise InspectorError("Canonical path escaped the library root") from exc
                current[record["path"]]["sha256"] = self.hash_local_file(target)
        elif missing:
            payload = self.ssh_python(
                REMOTE_ROM_HASHES,
                json.dumps([record["path"] for record in missing], ensure_ascii=False),
                timeout=3600,
            )
            try:
                received = json.loads(payload)
            except json.JSONDecodeError as exc:
                raise InspectorError("The device returned invalid ROM hashes") from exc
            for record in missing:
                digest = received.get(record["path"])
                if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                    raise InspectorError("The device returned an incomplete ROM hash set")
                current[record["path"]]["sha256"] = digest

        self.library_hashes[side] = current
        return [current[record["path"]] for record in records]

    @staticmethod
    def _entry_id(status: str, canonical: dict | None, armada: dict | None) -> str:
        identity = "\0".join([
            status,
            canonical["path"] if canonical else "",
            armada["path"] if armada else "",
        ])
        return hashlib.sha256(identity.encode()).hexdigest()[:24]

    def _comparison_entry(
        self,
        status: str,
        canonical: dict | None,
        armada: dict | None,
        device_games: dict[str, dict],
    ) -> dict:
        record = armada or canonical
        assert record is not None
        game = device_games.get(armada["path"].casefold(), {}) if armada else {}
        name = game.get("name") or PurePosixPath(record["path"]).stem
        system = record["system"]
        automatic = system in STABLE_TRANSFER_SYSTEMS
        if automatic:
            note = "Automatic single-file transfer is supported. ES-DE may still need a metadata or collection refresh."
        else:
            note = "Manual workflow required: this platform may need companion files, emulator setup, metadata, or path-specific configuration."
        return {
            "id": self._entry_id(status, canonical, armada),
            "status": status,
            "name": name,
            "system": system,
            "size": int((armada or canonical)["size"]),
            "canonical": canonical,
            "armada": armada,
            "management": {
                "mode": "automatic" if automatic else "manual",
                "note": note,
                "actions": (
                    ["deploy"] if status == "not-deployed" else
                    ["download"] if status == "missing-canonical" else
                    ["remove"] if status == "deployed" else []
                ) if automatic else [],
            },
        }

    def build_comparison(self, canonical: list[dict], armada: list[dict]) -> dict:
        device_games = {
            game["path"].casefold(): game
            for game in (self.catalog or {}).get("games", [])
            if game.get("system") in MANAGED_SYSTEMS
        }
        unused_armada = set(range(len(armada)))
        unused_canonical = set(range(len(canonical)))
        entries = []

        by_content: dict[tuple, list[int]] = {}
        for index, record in enumerate(armada):
            by_content.setdefault((record["system"], record["size"], record["sha256"]), []).append(index)
        for c_index, record in enumerate(canonical):
            candidates = [
                index for index in by_content.get((record["system"], record["size"], record["sha256"]), [])
                if index in unused_armada
            ]
            if not candidates:
                continue
            a_index = next(
                (index for index in candidates if armada[index]["path"].casefold() == record["path"].casefold()),
                candidates[0],
            )
            unused_canonical.remove(c_index)
            unused_armada.remove(a_index)
            entries.append(self._comparison_entry("deployed", record, armada[a_index], device_games))

        armada_by_path = {armada[index]["path"].casefold(): index for index in unused_armada}
        for c_index in list(unused_canonical):
            a_index = armada_by_path.get(canonical[c_index]["path"].casefold())
            if a_index is None or a_index not in unused_armada:
                continue
            unused_canonical.remove(c_index)
            unused_armada.remove(a_index)
            entries.append(self._comparison_entry("content-differs", canonical[c_index], armada[a_index], device_games))

        for index in sorted(unused_canonical):
            entries.append(self._comparison_entry("not-deployed", canonical[index], None, device_games))
        for index in sorted(unused_armada):
            entries.append(self._comparison_entry("missing-canonical", None, armada[index], device_games))

        entries.sort(key=lambda entry: (entry["name"].casefold(), entry["system"], entry["id"]))
        counts = {key: 0 for key in ("deployed", "not-deployed", "missing-canonical", "content-differs")}
        for entry in entries:
            counts[entry["status"]] += 1
        return {
            "generatedAt": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "canonicalRoot": str(self.canonical_root),
            "counts": counts,
            "entries": entries,
        }

    def refresh_library_comparison(self) -> dict:
        with self.library_lock:
            catalog, _ = self.refresh()
            remote_manifest = catalog.get("romFiles")
            if not isinstance(remote_manifest, list):
                raise InspectorError("Refresh the device snapshot before comparing libraries")
            canonical = self.complete_hashes("canonical", self.canonical_inventory())
            # Keep completed local hashes even if the device disconnects or a
            # remote-only manifest problem aborts the second half of the pass.
            self.save_library_cache()
            armada = self.complete_hashes("armada", self.normalize_rom_manifest(remote_manifest))
            self.library_comparison = self.build_comparison(canonical, armada)
            self.save_library_cache()
            return self.library_comparison

    @staticmethod
    def public_comparison(comparison: dict | None) -> dict | None:
        if comparison is None:
            return None
        result = json.loads(json.dumps(comparison))
        for entry in result.get("entries", []):
            for side in ("canonical", "armada"):
                record = entry.get(side)
                if record:
                    record.pop("sha256", None)
                    record.pop("mtimeNs", None)
        return result

    def library_payload(self) -> dict:
        return {
            "hasComparison": self.library_comparison is not None,
            "changesEnabled": self.changes_enabled,
            "canonicalRoot": str(self.canonical_root),
            "stableSystems": sorted(STABLE_TRANSFER_SYSTEMS),
            "sessionToken": self.session_token if self.changes_enabled else "",
            "comparison": self.public_comparison(self.library_comparison),
        }

    def ssh_python(
        self,
        code: str,
        argument: str | None = None,
        *,
        binary: bool = False,
        timeout: int = 30,
    ):
        remote = "python3 -"
        if argument is not None:
            argument64 = base64.b64encode(argument.encode()).decode("ascii")
            remote += f" {argument64}"
        try:
            result = subprocess.run(
                [
                    "ssh.exe" if sys.platform == "win32" else "ssh",
                    "-o", "BatchMode=yes",
                    "-o", "ConnectTimeout=8",
                    self.ssh_target,
                    remote,
                ],
                input=code.encode(),
                capture_output=True,
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise InspectorError(f"Could not reach {self.ssh_target}: {exc}") from exc
        if result.returncode:
            detail = result.stderr.decode(errors="replace").strip()
            raise InspectorError(detail or f"SSH exited with code {result.returncode}")
        return result.stdout if binary else result.stdout.decode("utf-8")

    @staticmethod
    def _validated_media_path(relative: str) -> PurePosixPath:
        path = PurePosixPath(relative)
        if path.is_absolute() or ".." in path.parts or path.parts[:2] != ALLOWED_MEDIA_ROOT.parts:
            raise InspectorError("Invalid media path")
        if path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg"}:
            raise InspectorError("Unsupported media type")
        return path

    @classmethod
    def legacy_media_cache_path(cls, relative: str) -> Path:
        path = cls._validated_media_path(relative)
        key = hashlib.sha256(relative.encode()).hexdigest()
        return MEDIA_CACHE / f"{key}{path.suffix.lower()}"

    @classmethod
    def media_cache_path(cls, record: dict) -> Path:
        relative = record["path"]
        path = cls._validated_media_path(relative)
        identity = f"{relative}\0{record['size']}\0{record['mtimeNs']}"
        key = hashlib.sha256(identity.encode()).hexdigest()
        return MEDIA_CACHE / f"{key}{path.suffix.lower()}"

    @classmethod
    def normalize_manifest(cls, records: list[dict]) -> dict[str, dict]:
        manifest = {}
        for raw in records:
            if not isinstance(raw, dict) or not isinstance(raw.get("path"), str):
                raise InspectorError("The device returned an invalid media manifest")
            try:
                size = int(raw["size"])
                mtime_ns = int(raw["mtimeNs"])
            except (KeyError, TypeError, ValueError) as exc:
                raise InspectorError("The device returned an invalid media manifest") from exc
            if size < 0 or mtime_ns < 0:
                raise InspectorError("The device returned an invalid media manifest")
            cls._validated_media_path(raw["path"])
            record = {"path": raw["path"], "size": size, "mtimeNs": mtime_ns}
            if record["path"] in manifest:
                raise InspectorError("The device returned a duplicate media path")
            manifest[record["path"]] = record
        return manifest

    @staticmethod
    def media_batches(records: list[dict]):
        batch = []
        batch_bytes = 0
        for record in records:
            if batch and (len(batch) >= MEDIA_BATCH_FILES or batch_bytes + record["size"] > MEDIA_BATCH_BYTES):
                yield batch
                batch = []
                batch_bytes = 0
            batch.append(record)
            batch_bytes += record["size"]
        if batch:
            yield batch

    def fetch_media_batch(self, batch: list[dict]) -> None:
        payload = self.ssh_python(
            REMOTE_MEDIA_ARCHIVE,
            json.dumps(batch, ensure_ascii=False),
            binary=True,
            timeout=180,
        )
        received = set()
        try:
            with tarfile.open(fileobj=io.BytesIO(payload), mode="r:*") as archive:
                for member in archive:
                    if not member.isfile() or not member.name.isdigit():
                        raise InspectorError("The device returned an invalid media archive")
                    index = int(member.name)
                    if index < 0 or index >= len(batch) or index in received:
                        raise InspectorError("The device returned an invalid media archive")
                    record = batch[index]
                    if member.size != record["size"]:
                        raise InspectorError(
                            f"Artwork changed during refresh: {record['path']}"
                        )
                    source = archive.extractfile(member)
                    if source is None:
                        raise InspectorError("The device returned an invalid media archive")
                    destination = self.media_cache_path(record)
                    temporary = destination.with_suffix(destination.suffix + ".new")
                    try:
                        with source, temporary.open("wb") as output:
                            shutil.copyfileobj(source, output)
                        if temporary.stat().st_size != record["size"]:
                            raise InspectorError(
                                f"Artwork transfer was incomplete: {record['path']}"
                            )
                        temporary.replace(destination)
                    finally:
                        if temporary.exists():
                            temporary.unlink()
                    received.add(index)
        except (tarfile.TarError, OSError) as exc:
            raise InspectorError(f"The device returned an invalid media archive: {exc}") from exc
        if len(received) != len(batch):
            raise InspectorError("The device returned an incomplete media archive")

    def refresh(self) -> tuple[dict, dict]:
        with self.lock:
            try:
                if not ROM_SCANNER.is_file():
                    raise InspectorError(f"Missing logical-ROM scanner: {ROM_SCANNER}")
                classifier64 = base64.b64encode(ROM_SCANNER.read_bytes()).decode("ascii")
                exporter = REMOTE_EXPORTER.replace("__CLASSIFIER_B64__", classifier64)
                payload = self.ssh_python(exporter)
                catalog = json.loads(payload)
                manifest = self.normalize_manifest(catalog.pop("mediaFiles"))

                referenced = {
                    relative
                    for game in catalog.get("games", [])
                    for relative in game.get("media", {}).values()
                }
                absent = referenced - manifest.keys()
                if absent:
                    raise InspectorError("The device returned an incomplete media manifest")

                CACHE.mkdir(parents=True, exist_ok=True)
                MEDIA_CACHE.mkdir(parents=True, exist_ok=True)

                reused_legacy = 0
                if self.legacy_snapshot:
                    for record in manifest.values():
                        destination = self.media_cache_path(record)
                        legacy = self.legacy_media_cache_path(record["path"])
                        if (
                            not destination.is_file()
                            and legacy.is_file()
                            and legacy.stat().st_size == record["size"]
                        ):
                            shutil.copyfile(legacy, destination)
                            reused_legacy += 1

                missing = [
                    record for record in manifest.values()
                    if not self.media_cache_path(record).is_file()
                    or self.media_cache_path(record).stat().st_size != record["size"]
                ]
                for batch in self.media_batches(missing):
                    self.fetch_media_batch(batch)

                incomplete = [
                    record["path"] for record in manifest.values()
                    if not self.media_cache_path(record).is_file()
                    or self.media_cache_path(record).stat().st_size != record["size"]
                ]
                if incomplete:
                    raise InspectorError("The local artwork mirror is incomplete")

                snapshot = {
                    "schemaVersion": SNAPSHOT_SCHEMA_VERSION,
                    "catalog": catalog,
                    "mediaFiles": list(manifest.values()),
                }
                temporary = CATALOG_CACHE.with_suffix(".json.new")
                temporary.write_text(
                    json.dumps(snapshot, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                temporary.replace(CATALOG_CACHE)
            except (InspectorError, KeyError, OSError, TypeError, json.JSONDecodeError) as exc:
                self.last_error = str(exc)
                raise InspectorError(self.last_error) from exc

            self.catalog = catalog
            self.media_manifest = manifest
            self.legacy_snapshot = False
            self.mirror_complete = True
            self.last_error = ""
            try:
                draft = json.loads(COLLECTIONS_MANIFEST.read_text(encoding="utf-8"))
                if draft.get("seedFromDevice") is True:
                    self.write_collection_manifest(self.device_collection_manifest())
            except (OSError, TypeError, json.JSONDecodeError) as exc:
                raise InspectorError(f"Could not initialize the manual collection manifest: {exc}") from exc
            expected = {self.media_cache_path(record).name for record in manifest.values()}
            for cached in MEDIA_CACHE.iterdir():
                if cached.is_file() and cached.name not in expected:
                    try:
                        cached.unlink()
                    except OSError:
                        pass

            sync = {
                "files": len(manifest),
                "downloadedFiles": len(missing),
                "downloadedBytes": sum(record["size"] for record in missing),
                "reusedLegacyFiles": reused_legacy,
            }
            self.last_sync = sync
            return catalog, sync

    def media(self, relative: str) -> tuple[Path, str]:
        self._validated_media_path(relative)
        record = self.media_manifest.get(relative)
        if record is not None:
            cached = self.media_cache_path(record)
        elif self.legacy_snapshot:
            cached = self.legacy_media_cache_path(relative)
        else:
            raise InspectorError("Media path is not part of the local snapshot")
        if not cached.is_file():
            raise InspectorError("Media is missing from the local mirror; refresh from device")
        mime = mimetypes.guess_type(cached.name)[0] or "application/octet-stream"
        return cached, mime

    @staticmethod
    def sftp_quote(value: str) -> str:
        if "\n" in value or "\r" in value:
            raise InspectorError("A transfer path contains an unsupported newline")
        return '"' + value.replace("\\", "/").replace('"', '\\"') + '"'

    def run_sftp(self, commands: list[str], *, timeout: int = 3600) -> None:
        executable = "sftp.exe" if sys.platform == "win32" else "sftp"
        try:
            result = subprocess.run(
                [
                    executable,
                    "-q",
                    "-b", "-",
                    "-o", "BatchMode=yes",
                    "-o", "ConnectTimeout=8",
                    self.ssh_target,
                ],
                input=("\n".join(commands) + "\n").encode(),
                capture_output=True,
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise InspectorError(f"SFTP failed: {exc}") from exc
        if result.returncode != 0:
            detail = result.stderr.decode(errors="replace").strip()
            raise InspectorError(detail or f"SFTP exited with code {result.returncode}")

    def comparison_entry(self, entry_id: str, action: str) -> dict:
        if not self.changes_enabled:
            raise InspectorError("Restart the inspector with -EnableLibraryChanges to manage deployments")
        if self.library_comparison is None:
            raise InspectorError("Compare the libraries before managing deployments")
        entry = next(
            (item for item in self.library_comparison.get("entries", []) if item.get("id") == entry_id),
            None,
        )
        if entry is None:
            raise InspectorError("The selected comparison entry is no longer available")
        if action not in entry.get("management", {}).get("actions", []):
            raise InspectorError("This game requires a manual workflow")
        return entry

    def canonical_target(self, record: dict) -> Path:
        relative = PurePosixPath(record["path"])
        root = self.canonical_root.resolve()
        target = (root / Path(*relative.parts)).resolve()
        try:
            target.relative_to(root)
        except ValueError as exc:
            raise InspectorError("Canonical path escaped the library root") from exc
        return target

    def deploy_entry(self, entry: dict) -> dict:
        record = entry["canonical"]
        source = self.canonical_target(record)
        if not source.is_file() or source.stat().st_size != record["size"]:
            raise InspectorError("The canonical file changed after comparison")
        if self.hash_local_file(source) != record["sha256"]:
            raise InspectorError("The canonical file changed after comparison")

        payload = json.dumps({"path": record["path"], "size": record["size"]}, ensure_ascii=False)
        remote_text = self.ssh_python(REMOTE_ROM_PREPARE_UPLOAD, payload)
        remote_target = PurePosixPath(remote_text.strip())
        try:
            remote_target.relative_to(REMOTE_ROM_ROOT)
        except ValueError as exc:
            raise InspectorError("The device returned an unsafe upload path") from exc
        temporary = remote_target.with_name(remote_target.name + ".rp6-inspector-part")
        self.run_sftp([
            f"put -p {self.sftp_quote(str(source))} {self.sftp_quote(temporary.as_posix())}",
            f"rename {self.sftp_quote(temporary.as_posix())} {self.sftp_quote(remote_target.as_posix())}",
        ])
        received = json.loads(self.ssh_python(
            REMOTE_ROM_HASHES,
            json.dumps([record["path"]], ensure_ascii=False),
            timeout=3600,
        ))
        if received.get(record["path"]) != record["sha256"]:
            raise InspectorError("The uploaded game failed SHA-256 verification")
        return {
            "message": "Game transferred to Armada and SHA-256 verified. Restart or rescan ES-DE if metadata or collections do not update automatically.",
        }

    def download_entry(self, entry: dict) -> dict:
        record = entry["armada"]
        relative = PurePosixPath(record["path"])
        destination = (INBOX_ROOT / Path(*relative.parts)).resolve()
        inbox_root = INBOX_ROOT.resolve()
        try:
            destination.relative_to(inbox_root)
        except ValueError as exc:
            raise InspectorError("Inbox path escaped its root") from exc
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.is_file():
            if destination.stat().st_size == record["size"] and self.hash_local_file(destination) == record["sha256"]:
                return {"message": "The verified Armada file is already present in ROMs\\_inbox."}
            raise InspectorError("A different inbox file already exists at the destination")
        temporary = destination.with_name(destination.name + ".rp6-inspector-part")
        if temporary.exists():
            temporary.unlink()
        remote = (REMOTE_ROM_ROOT / relative).as_posix()
        try:
            self.run_sftp([f"get -p {self.sftp_quote(remote)} {self.sftp_quote(str(temporary))}"])
            if temporary.stat().st_size != record["size"] or self.hash_local_file(temporary) != record["sha256"]:
                raise InspectorError("The downloaded game failed SHA-256 verification")
            temporary.replace(destination)
        finally:
            if temporary.exists():
                temporary.unlink()
        return {
            "message": "Game downloaded and verified under ROMs\\_inbox\\from-armada. Review it before adding it to D:\\ROMS.",
        }

    def remove_entry(self, entry: dict, confirmed: bool) -> dict:
        if not confirmed:
            raise InspectorError("Removal requires explicit confirmation")
        canonical = entry["canonical"]
        armada = entry["armada"]
        source = self.canonical_target(canonical)
        if (
            not source.is_file()
            or source.stat().st_size != canonical["size"]
            or self.hash_local_file(source) != canonical["sha256"]
            or canonical["sha256"] != armada["sha256"]
        ):
            raise InspectorError("Removal is blocked because the canonical recovery copy is not an exact match")
        self.ssh_python(
            REMOTE_ROM_REMOVE,
            json.dumps({"path": armada["path"], "sha256": armada["sha256"]}, ensure_ascii=False),
            timeout=3600,
        )
        return {
            "message": "Verified Armada payload removed. The canonical copy remains in D:\\ROMS; regenerate ES-DE collections if a stale entry remains.",
        }

    def library_action(self, action: str, entry_id: str, confirmed: bool = False) -> dict:
        with self.operation_lock:
            entry = self.comparison_entry(entry_id, action)
            if action == "deploy":
                return self.deploy_entry(entry)
            if action == "download":
                return self.download_entry(entry)
            if action == "remove":
                return self.remove_entry(entry, confirmed)
            raise InspectorError("Unknown library action")


def handler_factory(state: InspectorState):
    class InspectorHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(ROOT / "static"), **kwargs)

        def log_message(self, format: str, *args) -> None:
            if self.path.startswith("/api/media"):
                return
            super().log_message(format, *args)

        def send_json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def read_json(self) -> dict:
            if not self.headers.get("Content-Type", "").lower().startswith("application/json"):
                raise InspectorError("JSON request required")
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError as exc:
                raise InspectorError("Invalid request length") from exc
            if length < 2 or length > 2 * 1024 * 1024:
                raise InspectorError("Invalid request body")
            try:
                body = json.loads(self.rfile.read(length))
            except json.JSONDecodeError as exc:
                raise InspectorError("Invalid JSON request") from exc
            if not isinstance(body, dict):
                raise InspectorError("Invalid JSON request")
            return body

        def trusted_local_request(self) -> bool:
            hostname = urlparse("//" + self.headers.get("Host", "")).hostname
            if hostname not in {"127.0.0.1", "localhost", "::1"}:
                return False
            origin = self.headers.get("Origin")
            if not origin:
                return True
            try:
                parsed = urlparse(origin)
                return (
                    parsed.scheme == "http"
                    and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
                    and parsed.port == self.server.server_port
                )
            except ValueError:
                return False

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/api/catalog":
                if state.catalog is None:
                    self.send_json({"error": state.last_error or "No snapshot is available"}, HTTPStatus.SERVICE_UNAVAILABLE)
                else:
                    self.send_json(state.browser_catalog())
                return
            if parsed.path == "/api/media":
                relative = parse_qs(parsed.query).get("path", [""])[0]
                try:
                    cached, mime = state.media(relative)
                except InspectorError as exc:
                    self.send_error(HTTPStatus.NOT_FOUND, str(exc))
                    return
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Length", str(cached.stat().st_size))
                self.send_header("Cache-Control", "public, max-age=86400")
                self.end_headers()
                with cached.open("rb") as source:
                    shutil.copyfileobj(source, self.wfile)
                return
            if parsed.path == "/api/status":
                self.send_json({
                    "apiVersion": SNAPSHOT_SCHEMA_VERSION,
                    "hasCatalog": state.catalog is not None,
                    "localMirrorComplete": state.mirror_complete,
                    "lastError": state.last_error,
                })
                return
            if parsed.path == "/api/library":
                if not self.trusted_local_request():
                    self.send_json({"error": "Localhost request required"}, HTTPStatus.FORBIDDEN)
                    return
                self.send_json(state.library_payload())
                return
            if parsed.path == "/api/collections":
                if not self.trusted_local_request():
                    self.send_json({"error": "Localhost request required"}, HTTPStatus.FORBIDDEN)
                    return
                try:
                    self.send_json(state.collections_payload())
                except InspectorError as exc:
                    self.send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                return
            super().do_GET()

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            if path == "/api/refresh":
                try:
                    catalog, sync = state.refresh()
                except InspectorError as exc:
                    self.send_json({"error": str(exc)}, HTTPStatus.BAD_GATEWAY)
                    return
                self.send_json({"catalog": state.browser_catalog(), "sync": sync})
                return

            if path == "/api/library/refresh":
                try:
                    comparison = state.refresh_library_comparison()
                except InspectorError as exc:
                    self.send_json({"error": str(exc)}, HTTPStatus.BAD_GATEWAY)
                    return
                self.send_json({"comparison": state.public_comparison(comparison)})
                return

            if path == "/api/library/action":
                try:
                    if not self.trusted_local_request():
                        raise InspectorError("Localhost request required")
                    if not secrets.compare_digest(self.headers.get("X-RP6-Token", ""), state.session_token):
                        raise InspectorError("Invalid library-management session token")
                    body = self.read_json()
                    action = body.get("action")
                    entry_id = body.get("entryId")
                    if not isinstance(action, str) or not isinstance(entry_id, str):
                        raise InspectorError("Invalid library action")
                    result = state.library_action(action, entry_id, body.get("confirmed") is True)
                except InspectorError as exc:
                    self.send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                    return
                self.send_json(result)
                return

            if path in {"/api/collections/save", "/api/collections/publish"}:
                try:
                    if not self.trusted_local_request():
                        raise InspectorError("Localhost request required")
                    if not secrets.compare_digest(self.headers.get("X-RP6-Token", ""), state.session_token):
                        raise InspectorError("Invalid collection-management session token")
                    body = self.read_json()
                    if path.endswith("/save"):
                        manifest = body.get("manifest")
                        if not isinstance(manifest, dict):
                            raise InspectorError("Invalid manual collection manifest")
                        result = state.save_collections(manifest)
                    else:
                        result = state.publish_collections(body.get("confirmed") is True)
                except InspectorError as exc:
                    status = HTTPStatus.BAD_GATEWAY if path.endswith("/publish") else HTTPStatus.BAD_REQUEST
                    self.send_json({"error": str(exc)}, status)
                    return
                self.send_json(result)
                return

            self.send_error(HTTPStatus.NOT_FOUND)

    return InspectorHandler


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ssh-target", default="pocket6-linux", help="saved SSH host (default: pocket6-linux)")
    parser.add_argument("--host", default="127.0.0.1", help="listen address (default: localhost only)")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--canonical-root", type=Path, default=DEFAULT_CANONICAL_ROOT)
    parser.add_argument("--enable-library-changes", action="store_true", help="allow verified stable-platform deployment actions")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--refresh", action="store_true", help="sync the complete snapshot before starting")
    parser.add_argument("--no-refresh", action="store_true", help=argparse.SUPPRESS)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    state = InspectorState(args.ssh_target, args.canonical_root, args.enable_library_changes)
    if args.refresh and not args.no_refresh:
        try:
            catalog, sync = state.refresh()
            print(
                f"Refreshed {len(catalog['games'])} games and "
                f"{sync['files']} media files from {args.ssh_target}."
            )
        except InspectorError as exc:
            if state.catalog is None:
                print(f"ERROR: {exc}", file=sys.stderr)
                return 2
            print(f"WARNING: refresh failed; using cached snapshot: {exc}", file=sys.stderr)

    server = ThreadingHTTPServer((args.host, args.port), handler_factory(state))
    url = f"http://{args.host}:{args.port}/"
    print(f"Library inspector: {url}")
    print("Browsing and collection drafting use only the local snapshot.")
    print("Device access occurs only on refresh, library actions, or explicit collection publishing.")
    print(
        "Library changes are enabled for stable platforms."
        if args.enable_library_changes
        else "Library changes are disabled; restart with --enable-library-changes to enable them."
    )
    print("Press Ctrl+C to stop.")
    if not args.no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
