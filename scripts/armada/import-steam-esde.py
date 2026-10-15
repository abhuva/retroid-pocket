#!/usr/bin/env python3
"""Import locally installed Steam games into the Armada ES-DE library.

Steam remains responsible for the games themselves. This helper copies only
existing .desktop launchers and downloads public Steam Store metadata/media.
It never reads account data or enumerates the uninstalled Steam library.
"""

from __future__ import annotations

import argparse
import configparser
import datetime as dt
import html
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET


HOME = Path.home()
STEAM = HOME / ".local" / "share" / "Steam"
ROMS = HOME / "ROMs" / "steam"
GAMELIST_DIR = HOME / "ES-DE" / "gamelists" / "steam"
GAMELIST = GAMELIST_DIR / "gamelist.xml"
MEDIA = HOME / "ES-DE" / "downloaded_media" / "steam"
BACKUPS = HOME / "retroid-pocket-backups"
USER_AGENT = "Retroid-Pocket-ESDE-Importer/1.0"

# GRID (2008) is installed but delisted, so its public Store API record is no
# longer available. Keep the small fallback explicit and auditable.
MANUAL_STORE_DATA = {
    "12750": {
        "name": "GRID",
        "short_description": (
            "Build a racing career across Europe, the United States, and Japan, "
            "competing in disciplines ranging from touring cars to street races."
        ),
        "release_date": {"date": "Jun 3, 2008"},
        "developers": ["Codemasters"],
        "publishers": ["Codemasters"],
        "genres": [{"description": "Racing"}, {"description": "Simulation"}],
        "categories": [{"description": "Single-player"}],
        "screenshots": [
            {
                "path_full": (
                    "https://shared.fastly.steamstatic.com/store_item_assets/"
                    "steam/apps/12750/0000004321.jpg"
                )
            }
        ],
    }
}


class UserError(RuntimeError):
    pass


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def plain_text(value: str) -> str:
    parser = TextExtractor()
    parser.feed(value or "")
    return " ".join(html.unescape("".join(parser.parts)).split())


def require_armada() -> None:
    model = Path("/proc/device-tree/model")
    detected = model.read_bytes().replace(b"\0", b"").decode(errors="replace") if model.exists() else ""
    if "Retroid Pocket 6" not in detected:
        raise UserError("This helper is only intended for the inspected Retroid Pocket 6")


def esde_running() -> bool:
    return subprocess.run(
        ["pgrep", "-x", "es-de"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    ).returncode == 0


def request_bytes(url: str, timeout: int = 30) -> tuple[bytes, str]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(), response.headers.get_content_type()


def manifest_value(text: str, key: str) -> str:
    match = re.search(rf'^\s*"{re.escape(key)}"\s+"([^"]*)"\s*$', text, re.M)
    return match.group(1) if match else ""


def desktop_shortcuts() -> dict[str, Path]:
    result: dict[str, Path] = {}
    pattern = re.compile(r"(?:rungameid/|-applaunch\s+)(\d+)", re.I)
    for root in (HOME / "Desktop", HOME / ".local" / "share" / "applications"):
        if not root.is_dir():
            continue
        for path in sorted(root.glob("*.desktop")):
            parser = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                parser.read(path, encoding="utf-8")
                command = parser["Desktop Entry"].get("Exec", "")
            except (OSError, UnicodeError, KeyError, configparser.Error):
                continue
            match = pattern.search(command)
            if match:
                result.setdefault(match.group(1), path)
    return result


def installed_games() -> dict[str, dict[str, str | Path]]:
    shortcuts = desktop_shortcuts()
    games: dict[str, dict[str, str | Path]] = {}
    for manifest in sorted(STEAM.glob("steamapps/appmanifest_*.acf")):
        text = manifest.read_text(encoding="utf-8", errors="replace")
        app_id = manifest_value(text, "appid")
        install_dir = manifest_value(text, "installdir")
        launcher = shortcuts.get(app_id)
        if not launcher or not (STEAM / "steamapps" / "common" / install_dir).is_dir():
            continue
        games[app_id] = {
            "appid": app_id,
            "manifest_name": manifest_value(text, "name"),
            "launcher": launcher,
        }
    return games


def store_data(app_id: str) -> dict:
    url = f"https://store.steampowered.com/api/appdetails?appids={app_id}&l=english"
    try:
        raw, _ = request_bytes(url)
        response = json.loads(raw.decode("utf-8"))
        record = response[app_id]
    except (OSError, UnicodeError, json.JSONDecodeError, KeyError) as exc:
        raise UserError(f"Could not retrieve Steam Store metadata for {app_id}: {exc}") from exc
    if not record.get("success") or not isinstance(record.get("data"), dict):
        if app_id in MANUAL_STORE_DATA:
            return MANUAL_STORE_DATA[app_id]
        raise UserError(f"Steam Store returned no metadata for {app_id}")
    return record["data"]


def release_date(value: str) -> str:
    cleaned = value.strip()
    for form in ("%d %b, %Y", "%b %d, %Y", "%d %B, %Y", "%B %d, %Y", "%Y"):
        try:
            parsed = dt.datetime.strptime(cleaned, form)
            return parsed.strftime("%Y%m%dT000000")
        except ValueError:
            pass
    return ""


def metadata(app_id: str, data: dict, filename: str) -> dict[str, str]:
    genres = [item.get("description", "") for item in data.get("genres", [])]
    categories = [item.get("description", "") for item in data.get("categories", [])]
    result = {
        "path": f"./{filename}",
        "name": plain_text(data.get("name", "")),
        "desc": plain_text(data.get("short_description", "")),
        "releasedate": release_date(data.get("release_date", {}).get("date", "")),
        "developer": ", ".join(data.get("developers", [])),
        "publisher": ", ".join(data.get("publishers", [])),
        "genre": " / ".join(item for item in genres if item),
        "players": "1" if "Single-player" in categories else "",
        "steamAppId": app_id,
        "nomultiscrape": "true",
    }
    score = data.get("metacritic", {}).get("score")
    if isinstance(score, int) and 0 <= score <= 100:
        result["rating"] = f"{score / 100:.2f}".rstrip("0").rstrip(".")
    return {key: value for key, value in result.items() if value}


def load_gamelist() -> ET.Element:
    if not GAMELIST.is_file():
        return ET.Element("gameList")
    try:
        root = ET.parse(GAMELIST).getroot()
    except (OSError, ET.ParseError) as exc:
        raise UserError(f"Could not parse {GAMELIST}: {exc}") from exc
    if root.tag != "gameList":
        raise UserError(f"Unexpected root element in {GAMELIST}")
    return root


def set_game(root: ET.Element, values: dict[str, str]) -> None:
    game = next(
        (item for item in root.findall("game") if item.findtext("steamAppId") == values["steamAppId"]),
        None,
    )
    if game is None:
        game = ET.SubElement(root, "game")
    preserved = {
        child.tag: child.text or ""
        for child in game
        if child.tag in {"favorite", "playcount", "playtime", "lastplayed"}
    }
    game.clear()
    order = (
        "path", "name", "desc", "rating", "releasedate", "developer", "publisher",
        "genre", "players", "favorite", "playcount", "playtime", "lastplayed",
        "steamAppId", "nomultiscrape",
    )
    merged = values | preserved
    for key in order:
        if merged.get(key):
            ET.SubElement(game, key).text = merged[key]


def atomic_write_xml(root: ET.Element) -> None:
    GAMELIST_DIR.mkdir(parents=True, exist_ok=True)
    ET.indent(root, space="\t")
    temporary = GAMELIST.with_name(GAMELIST.name + ".rp6-new")
    ET.ElementTree(root).write(temporary, encoding="utf-8", xml_declaration=True)
    os.replace(temporary, GAMELIST)


def new_backup() -> Path:
    stamp = dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S%z")
    backup = BACKUPS / f"esde-steam-import-{stamp}"
    backup.mkdir(parents=True, exist_ok=False)
    targets = {"roms": ROMS, "gamelist": GAMELIST_DIR, "media": MEDIA}
    existed: dict[str, bool] = {}
    for label, source in targets.items():
        existed[label] = source.exists()
        if source.is_dir():
            shutil.copytree(source, backup / label)
    (backup / "state.json").write_text(json.dumps(existed, indent=2) + "\n", encoding="utf-8")
    (backup / "README.txt").write_text(
        "Backup made before importing Steam launchers and metadata into ES-DE.\n"
        "Restore with import-steam-esde.py rollback <this-directory> while ES-DE is stopped.\n",
        encoding="utf-8",
    )
    return backup


def save_media(directory: str, stem: str, urls: list[str]) -> Path:
    target_dir = MEDIA / directory
    target_dir.mkdir(parents=True, exist_ok=True)
    last_error = "no URLs supplied"
    for url in urls:
        try:
            content, content_type = request_bytes(url)
            if len(content) < 1024:
                raise OSError("response was too small to be artwork")
            extension = ".png" if content_type == "image/png" or content.startswith(b"\x89PNG") else ".jpg"
            target = target_dir / f"{stem}{extension}"
            temporary = target.with_name(target.name + ".rp6-new")
            temporary.write_bytes(content)
            os.replace(temporary, target)
            for old in target_dir.glob(f"{stem}.*"):
                if old != target and not old.name.endswith(".rp6-new"):
                    old.unlink()
            return target
        except (OSError, urllib.error.URLError) as exc:
            last_error = str(exc)
    raise UserError(f"Could not download {directory} media for {stem}: {last_error}")


def save_cached_media(directory: str, stem: str, source: Path) -> Path | None:
    if not source.is_file() or source.stat().st_size < 1024:
        return None
    content = source.read_bytes()
    extension = ".png" if content.startswith(b"\x89PNG") else ".jpg"
    target_dir = MEDIA / directory
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{stem}{extension}"
    temporary = target.with_name(target.name + ".rp6-new")
    temporary.write_bytes(content)
    os.replace(temporary, target)
    for old in target_dir.glob(f"{stem}.*"):
        if old != target and not old.name.endswith(".rp6-new"):
            old.unlink()
    return target


def import_games(app_ids: list[str]) -> None:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before importing Steam entries")
    games = installed_games()
    missing = [app_id for app_id in app_ids if app_id not in games]
    if missing:
        raise UserError(f"Not locally installed with a desktop shortcut: {', '.join(missing)}")
    prepared = [(app_id, games[app_id], store_data(app_id)) for app_id in app_ids]
    backup = new_backup()
    root = load_gamelist()
    for app_id, local, data in prepared:
        launcher = Path(local["launcher"])
        ROMS.mkdir(parents=True, exist_ok=True)
        destination = ROMS / launcher.name
        shutil.copy2(launcher, destination)
        set_game(root, metadata(app_id, data, destination.name))
        screenshot_urls = [item.get("path_full", "") for item in data.get("screenshots", [])]
        screenshot_urls = [url for url in screenshot_urls if url]
        cover_urls = [
            f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{app_id}/library_600x900_2x.jpg",
            f"https://cdn.cloudflare.steamstatic.com/steam/apps/{app_id}/library_600x900_2x.jpg",
            data.get("header_image", ""),
        ]
        cache = STEAM / "appcache" / "librarycache" / app_id
        cover = save_cached_media("covers", destination.stem, cache / "library_600x900.jpg")
        if cover is None:
            cover = save_media("covers", destination.stem, [url for url in cover_urls if url])
        try:
            screenshot = save_media("screenshots", destination.stem, screenshot_urls)
        except UserError:
            screenshot = save_cached_media("screenshots", destination.stem, cache / "library_hero.jpg")
            if screenshot is None:
                raise
        print(f"Imported {data.get('name', local['manifest_name'])}: {cover.name}, {screenshot.name}")
    atomic_write_xml(root)
    print(f"Backup: {backup}")


def print_plan() -> None:
    require_armada()
    games = installed_games()
    for app_id, local in sorted(games.items(), key=lambda item: str(item[1]["manifest_name"]).casefold()):
        data = store_data(app_id)
        values = metadata(app_id, data, Path(local["launcher"]).name)
        screenshots = len(data.get("screenshots", []))
        print(f"{app_id}\t{values.get('name')}\t{values.get('genre', 'none')}\tscreenshots={screenshots}")
    print(f"Installed games eligible for import: {len(games)}")


def print_status() -> None:
    require_armada()
    games = installed_games()
    root = load_gamelist()
    entries = {
        (game.findtext("steamAppId") or "").strip(): game
        for game in root.findall("game")
        if (game.findtext("steamAppId") or "").strip()
    }
    problems: list[str] = []
    for app_id, local in sorted(games.items()):
        game = entries.get(app_id)
        if game is None:
            problems.append(f"missing gamelist entry: {app_id} {local['manifest_name']}")
            continue
        relative = (game.findtext("path") or "").removeprefix("./")
        stem = Path(relative).stem
        if not relative or not (ROMS / relative).is_file():
            problems.append(f"missing launcher: {app_id} {local['manifest_name']}")
        for field in ("name", "desc", "releasedate", "developer", "publisher", "genre"):
            if not (game.findtext(field) or "").strip():
                problems.append(f"missing {field}: {app_id} {local['manifest_name']}")
        if not any((MEDIA / "covers").glob(f"{stem}.*")):
            problems.append(f"missing cover: {app_id} {local['manifest_name']}")
        if not any((MEDIA / "screenshots").glob(f"{stem}.*")):
            problems.append(f"missing screenshot: {app_id} {local['manifest_name']}")
    extras = sorted(set(entries) - set(games))
    for app_id in extras:
        problems.append(f"gamelist entry is not currently installed: {app_id}")
    print(f"Installed games eligible for import: {len(games)}")
    print(f"Steam gamelist entries: {len(entries)}")
    print(f"Complete: {'yes' if not problems else 'no'}")
    for problem in problems:
        print(f"Problem: {problem}")


def rollback(path_arg: str) -> None:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before rolling back")
    backup = Path(path_arg).expanduser().resolve()
    try:
        backup.relative_to(BACKUPS.resolve())
    except ValueError as exc:
        raise UserError(f"Backup must be inside {BACKUPS}") from exc
    state_file = backup / "state.json"
    if not state_file.is_file():
        raise UserError(f"Not a Steam import backup: {backup}")
    state = json.loads(state_file.read_text(encoding="utf-8"))
    targets = {"roms": ROMS, "gamelist": GAMELIST_DIR, "media": MEDIA}
    for label, target in targets.items():
        if target.exists():
            shutil.rmtree(target)
        saved = backup / label
        if state.get(label) and saved.is_dir():
            shutil.copytree(saved, target)
    print(f"Restored: {backup}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("plan")
    subparsers.add_parser("status")
    importer = subparsers.add_parser("import")
    importer.add_argument("--appid", action="append", default=[])
    importer.add_argument("--all", action="store_true")
    restore = subparsers.add_parser("rollback")
    restore.add_argument("backup")
    args = parser.parse_args()
    try:
        if args.command == "plan":
            print_plan()
        elif args.command == "status":
            print_status()
        elif args.command == "rollback":
            rollback(args.backup)
        else:
            games = installed_games()
            app_ids = sorted(games) if args.all else args.appid
            if not app_ids:
                raise UserError("Choose --all or provide at least one --appid")
            import_games(app_ids)
    except UserError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
