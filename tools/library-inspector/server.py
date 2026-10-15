#!/usr/bin/env python3
"""Local, read-only ES-DE library inspector for the Retroid Pocket 6."""

from __future__ import annotations

import argparse
import base64
from dataclasses import dataclass
import hashlib
import json
import mimetypes
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import threading
import time
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
import webbrowser


ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".cache"
CATALOG_CACHE = CACHE / "catalog.json"
MEDIA_CACHE = CACHE / "media"
CLASSIFIER = ROOT.parent.parent / "scripts" / "armada" / "configure-esde-collections.py"
ALLOWED_MEDIA_ROOT = PurePosixPath("ES-DE/downloaded_media")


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
media_records = set()

# Reuse the exact tracked logical-ROM scanner. This avoids presenting PSX
# playlist components and other deliberately excluded files as real games.
classifier_source = base64.b64decode("__CLASSIFIER_B64__")
classifier_scope = {"__name__": "rp6_collection_classifier"}
exec(compile(classifier_source, "configure-esde-collections.py", "exec"), classifier_scope)
logical_paths = {
    path.relative_to(rom_root).as_posix().casefold(): path.relative_to(rom_root).as_posix()
    for path in classifier_scope["logical_roms"]()
}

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
            media_records.add(f"{relative}:{stat.st_size}:{stat.st_mtime_ns}")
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
    "mediaRevision": hashlib.sha256("\n".join(sorted(media_records)).encode()).hexdigest()[:16],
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


REMOTE_MEDIA_READER = r'''
import base64
import json
from pathlib import Path, PurePosixPath
import sys

allowed = PurePosixPath("ES-DE/downloaded_media")
relative_paths = json.loads(base64.b64decode(sys.argv[1]).decode("utf-8"))
result = {}
for value in relative_paths:
    relative = PurePosixPath(value)
    if relative.is_absolute() or ".." in relative.parts or relative.parts[:2] != allowed.parts:
        raise SystemExit("invalid media path")
    target = Path.home().joinpath(*relative.parts)
    if not target.is_file():
        continue
    result[value] = base64.b64encode(target.read_bytes()).decode("ascii")
print(json.dumps(result, separators=(",", ":")))
'''


class InspectorError(RuntimeError):
    """A safe, user-facing inspector error."""


@dataclass
class InspectorState:
    ssh_target: str
    catalog: dict | None = None
    last_error: str = ""

    def __post_init__(self) -> None:
        self.lock = threading.Lock()
        self.media_lock = threading.Lock()
        self.load_cache()

    def load_cache(self) -> None:
        if not CATALOG_CACHE.is_file():
            return
        try:
            self.catalog = json.loads(CATALOG_CACHE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            self.catalog = None

    def ssh_python(self, code: str, argument: str | None = None, *, binary: bool = False):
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
                timeout=30,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise InspectorError(f"Could not reach {self.ssh_target}: {exc}") from exc
        if result.returncode:
            detail = result.stderr.decode(errors="replace").strip()
            raise InspectorError(detail or f"SSH exited with code {result.returncode}")
        return result.stdout if binary else result.stdout.decode("utf-8")

    def refresh(self) -> dict:
        with self.lock:
            try:
                if not CLASSIFIER.is_file():
                    raise InspectorError(f"Missing collection classifier: {CLASSIFIER}")
                classifier64 = base64.b64encode(CLASSIFIER.read_bytes()).decode("ascii")
                exporter = REMOTE_EXPORTER.replace("__CLASSIFIER_B64__", classifier64)
                payload = self.ssh_python(exporter)
                catalog = json.loads(payload)
            except (InspectorError, json.JSONDecodeError) as exc:
                self.last_error = str(exc)
                raise InspectorError(self.last_error) from exc
            CACHE.mkdir(parents=True, exist_ok=True)
            temporary = CATALOG_CACHE.with_suffix(".json.new")
            temporary.write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
            temporary.replace(CATALOG_CACHE)
            previous_revision = (self.catalog or {}).get("mediaRevision")
            if previous_revision and previous_revision != catalog.get("mediaRevision") and MEDIA_CACHE.is_dir():
                for cached in MEDIA_CACHE.iterdir():
                    if cached.is_file():
                        cached.unlink()
            self.catalog = catalog
            self.last_error = ""
            return catalog

    @staticmethod
    def media_cache_path(relative: str) -> Path:
        path = PurePosixPath(relative)
        if path.is_absolute() or ".." in path.parts or path.parts[:2] != ALLOWED_MEDIA_ROOT.parts:
            raise InspectorError("Invalid media path")
        suffix = path.suffix.lower()
        if suffix not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
            raise InspectorError("Unsupported media type")
        key = hashlib.sha256(relative.encode()).hexdigest() + suffix
        return MEDIA_CACHE / key

    def media_many(self, relatives: list[str]) -> None:
        unique = list(dict.fromkeys(relatives))
        if len(unique) > 80:
            raise InspectorError("A media batch is limited to 80 files")
        paths = {relative: self.media_cache_path(relative) for relative in unique}
        with self.media_lock:
            missing = [relative for relative, cached in paths.items() if not cached.is_file()]
            if not missing:
                return
            payload = self.ssh_python(REMOTE_MEDIA_READER, json.dumps(missing, ensure_ascii=False))
            try:
                received = json.loads(payload)
            except json.JSONDecodeError as exc:
                raise InspectorError("The device returned an invalid artwork batch") from exc
            MEDIA_CACHE.mkdir(parents=True, exist_ok=True)
            for relative, encoded in received.items():
                cached = paths.get(relative)
                if cached is None:
                    continue
                temporary = cached.with_suffix(cached.suffix + ".new")
                temporary.write_bytes(base64.b64decode(encoded))
                temporary.replace(cached)

    def media(self, relative: str) -> tuple[bytes, str]:
        cached = self.media_cache_path(relative)
        if not cached.is_file():
            self.media_many([relative])
        if not cached.is_file():
            raise InspectorError("Media file not found")
        mime = mimetypes.guess_type(cached.name)[0] or "application/octet-stream"
        return cached.read_bytes(), mime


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

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/api/catalog":
                if state.catalog is None:
                    self.send_json({"error": state.last_error or "No snapshot is available"}, HTTPStatus.SERVICE_UNAVAILABLE)
                else:
                    self.send_json(state.catalog)
                return
            if parsed.path == "/api/media":
                relative = parse_qs(parsed.query).get("path", [""])[0]
                try:
                    content, mime = state.media(relative)
                except InspectorError as exc:
                    self.send_error(HTTPStatus.NOT_FOUND, str(exc))
                    return
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Length", str(len(content)))
                self.send_header("Cache-Control", "public, max-age=86400")
                self.end_headers()
                self.wfile.write(content)
                return
            if parsed.path == "/api/status":
                self.send_json({"hasCatalog": state.catalog is not None, "lastError": state.last_error})
                return
            super().do_GET()

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            if path == "/api/media-batch":
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    if length < 1 or length > 65536:
                        raise InspectorError("Invalid media batch request")
                    body = json.loads(self.rfile.read(length))
                    paths = body.get("paths", [])
                    if not isinstance(paths, list) or not all(isinstance(value, str) for value in paths):
                        raise InspectorError("Invalid media path list")
                    state.media_many(paths)
                except (InspectorError, json.JSONDecodeError, ValueError) as exc:
                    self.send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                    return
                self.send_json({"cached": len(paths)})
                return
            if path != "/api/refresh":
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            try:
                catalog = state.refresh()
            except InspectorError as exc:
                self.send_json({"error": str(exc)}, HTTPStatus.BAD_GATEWAY)
                return
            self.send_json(catalog)

    return InspectorHandler


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ssh-target", default="pocket6-linux", help="saved SSH host (default: pocket6-linux)")
    parser.add_argument("--host", default="127.0.0.1", help="listen address (default: localhost only)")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--no-refresh", action="store_true", help="start from the last cached snapshot")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    state = InspectorState(args.ssh_target)
    if not args.no_refresh:
        try:
            catalog = state.refresh()
            print(f"Refreshed {len(catalog['games'])} games from {args.ssh_target}.")
        except InspectorError as exc:
            if state.catalog is None:
                print(f"ERROR: {exc}", file=sys.stderr)
                return 2
            print(f"WARNING: refresh failed; using cached snapshot: {exc}", file=sys.stderr)

    server = ThreadingHTTPServer((args.host, args.port), handler_factory(state))
    url = f"http://{args.host}:{args.port}/"
    print(f"Library inspector: {url}")
    print("Device access is read-only. Press Ctrl+C to stop.")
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
