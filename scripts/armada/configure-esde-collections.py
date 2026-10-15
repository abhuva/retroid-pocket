#!/usr/bin/env python3
"""Create and manage the owner's ES-DE custom collections.

Run this on the Retroid Pocket while Armada is booted.  The script deliberately
does not start ES-DE or the scraper.  It only writes the custom collection lists
and the small set of ES-DE settings needed for grouping and a lean English scrape.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET


HOME = Path.home()
ESDE = HOME / "ES-DE"
SETTINGS = ESDE / "settings" / "es_settings.xml"
COLLECTIONS = ESDE / "collections"
GAMELISTS = ESDE / "gamelists"
ROMS = HOME / "ROMs"
BACKUPS = HOME / "retroid-pocket-backups"

CATEGORY_ORDER = (
    "GTA Games",
    "Zelda",
    "Gargoyles Quest",
    "Action",
    "Action RPG",
    "Adventure",
    "RPG",
    "Tactical RPG",
    "Strategy",
    "Shooter",
    "Shoot 'em Up",
    "Platformer",
    "Beat 'em Up",
    "Fighting",
    "Racing",
    "Sports",
    "Pinball",
    "Puzzle",
    "Rhythm",
    "Simulation",
    "Party & Casual",
)

# The order is intentional: the first match wins, which makes every game appear
# exactly once.  Add future exceptions here rather than hand-editing generated
# collection files.
CATEGORY_PATTERNS = (
    ("GTA Games", re.compile(r"grand[ _.'-]*theft[ _.'-]*auto", re.I)),
    (
        "Racing Games",
        re.compile(
            r"mario[ _.'-]*kart|racing[ _.'-]*gears|v[ _.'-]*rally|"
            r"colin[ _.'-]*mcrae|burnout|hot[ _.'-]*wheels|"
            r"dustline(?:[ _.'-]*engine[ _.'-]*lab)?$",
            re.I,
        ),
    ),
    ("Pinball Games", re.compile(r"pinball", re.I)),
    ("Zelda", re.compile(r"zelda|minish", re.I)),
    (
        "Gargoyles Quest",
        re.compile(r"gargoyle|demon[’']?s[ _.'-]*crest", re.I),
    ),
)

SPECIAL_CATEGORIES = {"GTA Games", "Zelda", "Gargoyles Quest"}
GENRE_CATEGORIES = set(CATEGORY_ORDER) - SPECIAL_CATEGORIES

# ES-DE's scraped genres are the baseline. These rules normalize them into a
# small, useful set of overlapping collections.
GENRE_RULES = (
    (re.compile(r"action\s*rpg", re.I), {"Action", "Action RPG", "RPG"}),
    (re.compile(r"tactical\s*rpg", re.I), {"RPG", "Tactical RPG", "Strategy"}),
    (re.compile(r"japanese\s*rpg|role[ -]?playing", re.I), {"RPG"}),
    (re.compile(r"shoot\s*['’]?em\s*up", re.I), {"Shooter", "Shoot 'em Up"}),
    (re.compile(r"shooter", re.I), {"Shooter"}),
    (re.compile(r"platform", re.I), {"Platformer"}),
    (re.compile(r"beat\s*['’]?em\s*up|fighter\s+scrolling", re.I), {"Action", "Beat 'em Up"}),
    (re.compile(r"fighting", re.I), {"Fighting"}),
    (re.compile(r"adventure", re.I), {"Adventure"}),
    (re.compile(r"\baction\b", re.I), {"Action"}),
    (re.compile(r"strategy", re.I), {"Strategy"}),
    (re.compile(r"racing|driving", re.I), {"Racing"}),
    (re.compile(r"sports|golf|tennis|wrestling", re.I), {"Sports"}),
    (re.compile(r"pinball", re.I), {"Pinball"}),
    (re.compile(r"puzzle", re.I), {"Puzzle"}),
    (re.compile(r"rhythm", re.I), {"Rhythm"}),
    (re.compile(r"simulation", re.I), {"Simulation"}),
    (re.compile(r"casual|board game", re.I), {"Party & Casual"}),
)

# These title/path rules correct broad scrape labels, classify unscripted local
# games, and make hybrids discoverable in each relevant genre.
ADD_RULES_RAW = (
    (r"grand[ _.'-]*theft[ _.'-]*auto", {"GTA Games", "Action", "Adventure"}),
    (r"zelda|minish", {"Zelda", "Action", "Action RPG", "Adventure", "RPG"}),
    (r"gargoyle|demon['’]s[ _.'-]*crest", {"Gargoyles Quest", "Action", "Action RPG", "Adventure", "Platformer", "RPG"}),
    (r"castlevania.*(?:harmony|symphony|dracula x)", {"Action", "Action RPG", "Adventure", "Platformer", "RPG"}),
    (r"\bmetroid\b", {"Action", "Adventure", "Platformer", "Shooter"}),
    (r"\bshantae\b", {"Action", "Adventure", "Platformer"}),
    (r"monster hunter", {"Action", "Action RPG", "RPG"}),
    (r"half-minute hero", {"Action", "Action RPG", "RPG"}),
    (r"scurge", {"Action", "Action RPG", "RPG", "Shooter"}),
    (r"sword of mana|tales of phantasia|back to stone|juka and", {"Action", "Action RPG", "RPG"}),
    (r"sa?ga frontier|suikoden|mother 1\+2", {"RPG"}),
    (r"final fantasy tactics|lufia.*ruins of lore", {"RPG", "Tactical RPG", "Strategy"}),
    (r"harvest moon", {"RPG", "Simulation"}),
    (r"stranded kids", {"Adventure", "RPG"}),
    (r"advance guardian heroes", {"Action", "Beat 'em Up"}),
    (r"baldur['’]s gate|\bboktai\b|kingdom hearts|shining soul|summon night|return of the king", {"Action", "Action RPG", "RPG"}),
    (r"car battler joe", {"Action", "Action RPG", "RPG"}),
    (r"sigma star saga", {"Action", "Action RPG", "RPG", "Shooter", "Shoot 'em Up"}),
    (r"monster house", {"Action", "Adventure"}),
    (r"shaman king", {"Action", "Action RPG", "Adventure", "Platformer", "RPG"}),
    (r"resistance.*retribution", {"Action", "Shooter"}),
    (r"\balundra\b|legend of mana|blood omen", {"Action", "Action RPG", "Adventure", "RPG"}),
    (r"cave story", {"Action", "Adventure", "Platformer", "Shooter"}),
    (r"opentyrian", {"Shooter", "Shoot 'em Up"}),
    (r"iridion ii", {"Shooter", "Shoot 'em Up"}),
    (r"incredible hulk", {"Action", "Adventure"}),
    (r"shadow of the colossus", {"Action", "Adventure"}),
    (r"valkyrie profile", {"RPG"}),
    (r"patapon", {"Rhythm", "Strategy"}),
    (r"loco[ _-]?roco", {"Platformer", "Puzzle"}),
    (r"2 game pack.*hot wheels", {"Racing"}),
    (r"buu['’]s fury.*transformation", {"Action", "Action RPG", "Beat 'em Up", "RPG"}),
    (r"dr[. ]+mario.*puzzle league", {"Puzzle"}),
    (r"spider-man.*spider-man 2", {"Action", "Platformer"}),
    (r"sonic battle.*chuchu", {"Fighting", "Puzzle"}),
    (r"legacy of goku i.*ii", {"Action", "Action RPG", "RPG"}),
    (r"metal slug", {"Action", "Shooter"}),
    (r"parodius", {"Shooter", "Shoot 'em Up"}),
    (r"wario.?ware", {"Party & Casual"}),
    (r"mario party", {"Party & Casual"}),
    # Installed Steam titles whose public store genres are too broad to make
    # their useful cross-genre placement obvious.
    (r"\bbastion\b", {"Action", "Action RPG", "Adventure", "RPG"}),
    (r"dave the diver", {"Action", "Adventure", "RPG", "Simulation"}),
    (r"\bfez\b", {"Adventure", "Platformer", "Puzzle"}),
    (r"\bhades\b", {"Action", "Action RPG", "RPG"}),
    (r"\blimbo\b", {"Action", "Adventure", "Platformer", "Puzzle"}),
    (r"mirror['â€™]?s edge", {"Action", "Adventure", "Platformer"}),
    (r"\bsubnautica\b", {"Adventure", "Simulation"}),
    (r"the swapper", {"Action", "Adventure", "Platformer", "Puzzle"}),
    (r"vampire survivors", {"Action", "Action RPG", "RPG", "Shooter", "Shoot 'em Up", "Party & Casual"}),
    (r"wall world 2", {"Action", "Adventure", "RPG", "Shooter", "Strategy"}),
)
ADD_RULES = tuple((re.compile(pattern, re.I), categories) for pattern, categories in ADD_RULES_RAW)

REMOVE_RULES = (
    (re.compile(r"grand[ _.'-]*theft[ _.'-]*auto", re.I), {"Racing", "Shooter"}),
    (re.compile(r"loco[ _-]?roco", re.I), {"Strategy"}),
    (re.compile(r"gargoyle", re.I), {"Beat 'em Up"}),
)

SYSTEM_EXTENSIONS = {
    "gb": {".gb", ".zip", ".7z"},
    "gba": {".gba", ".zip", ".7z"},
    "gbc": {".gbc", ".zip", ".7z"},
    "megadrive": {".bin", ".gen", ".md", ".smd", ".zip", ".7z"},
    "n64": {".n64", ".v64", ".z64", ".zip", ".7z"},
    "nes": {".nes", ".zip", ".7z"},
    "ps2": {".bin", ".chd", ".cso", ".dump", ".gz", ".ima", ".img", ".iso", ".mdf", ".nrg"},
    "psp": {".chd", ".cso", ".iso", ".pbp"},
    "psx": {".7z", ".ccd", ".chd", ".cue", ".m3u", ".pbp"},
    "snes": {".sfc", ".smc", ".zip", ".7z"},
    "steam": {".desktop"},
}

LEGACY_COLLECTIONS = {"Racing Games", "Pinball Games", "Sonstiges"}

IGNORED_NAMES = {
    "gamelist.xml",
    "systeminfo.txt",
    "metadata.txt",
}
IGNORED_SUFFIXES = {".tmp", ".part"}

SETTING_VALUES = {
    "CollectionCustomGrouping": ("string", "never"),
    "CollectionSystemsCustom": ("string", ",".join(CATEGORY_ORDER)),
    "CollectionOnlySystemView": ("bool", "true"),
    "FavFirstCustom": ("bool", "true"),
    "DefaultSortOrder": ("string", "name, ascending"),
    "ScraperLanguage": ("string", "en"),
    "ScraperRegion": ("string", "eu"),
    # Anonymous ScreenScraper access is intentional until the owner explicitly
    # configures an account. Leaving this enabled with blank credentials can
    # turn a normal anonymous request into an invalid-account request.
    "ScraperUseAccountScreenScraper": ("bool", "false"),
    "ScraperInteractive": ("bool", "false"),
    "ScrapeGameNames": ("bool", "true"),
    "ScrapeMetadata": ("bool", "true"),
    "ScrapeRatings": ("bool", "true"),
    "ScrapeCovers": ("bool", "true"),
    "ScrapeScreenshots": ("bool", "true"),
    "ScrapeMarquees": ("bool", "true"),
    "ScrapeVideos": ("bool", "false"),
    "ScrapeManuals": ("bool", "false"),
    "ScrapeBackCovers": ("bool", "false"),
    "ScrapeFanArt": ("bool", "false"),
    "Scrape3DBoxes": ("bool", "false"),
    "ScrapePhysicalMedia": ("bool", "false"),
    "ScrapeTitleScreens": ("bool", "false"),
    "MiximageGenerate": ("bool", "true"),
    "MiximageIncludeBox": ("bool", "true"),
    "MiximageIncludeMarquee": ("bool", "true"),
    "MiximageIncludePhysicalMedia": ("bool", "false"),
}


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
    physical = sorted(
        path
        for path in ROMS.rglob("*")
        if path.is_file()
        and path.name not in IGNORED_NAMES
        and path.suffix.lower() not in IGNORED_SUFFIXES
        and path.relative_to(ROMS).parts[0].lower() in SYSTEM_EXTENSIONS
        and path.suffix.lower()
        in SYSTEM_EXTENSIONS[path.relative_to(ROMS).parts[0].lower()]
    )
    playlists = [path for path in physical if path.suffix.lower() == ".m3u"]
    referenced: set[Path] = set()
    for playlist in playlists:
        referenced.update(parse_m3u(playlist))

    logical: list[Path] = []
    for path in physical:
        suffix = path.suffix.lower()
        if suffix == ".bin":
            continue
        if suffix == ".cue":
            resolved = path.resolve()
            if resolved in referenced:
                continue
            # Some multi-track sets have an M3U beside CUE files whose names
            # extend the playlist stem (for example "Title - Track 1").
            if any(
                playlist.parent == path.parent
                and path.stem.casefold().startswith(playlist.stem.casefold())
                for playlist in playlists
            ):
                continue
        logical.append(path)
    return logical


def load_metadata() -> dict[str, tuple[str, str]]:
    metadata: dict[str, tuple[str, str]] = {}
    if not GAMELISTS.is_dir():
        return metadata
    for gamelist in sorted(GAMELISTS.glob("*/gamelist.xml")):
        system = gamelist.parent.name
        try:
            root = ET.parse(gamelist).getroot()
        except (ET.ParseError, OSError) as exc:
            raise UserError(f"Could not parse gamelist {gamelist}: {exc}") from exc
        for game in root.findall("game"):
            raw_path = (game.findtext("path") or "").strip()
            if not raw_path:
                continue
            relative = (Path(system) / raw_path.removeprefix("./")).as_posix()
            metadata[relative.casefold()] = (
                (game.findtext("name") or "").strip(),
                (game.findtext("genre") or "").strip(),
            )
    return metadata


def classify(paths: list[Path]) -> dict[str, list[Path]]:
    result = {category: [] for category in CATEGORY_ORDER}
    metadata = load_metadata()
    for path in paths:
        relative = path.relative_to(ROMS).as_posix()
        display_name, scraped_genre = metadata.get(relative.casefold(), ("", ""))
        searchable = f"{relative} {display_name}"
        categories: set[str] = set()
        for pattern, additions in GENRE_RULES:
            if pattern.search(scraped_genre):
                categories.update(additions)
        for pattern, additions in ADD_RULES:
            if pattern.search(searchable):
                categories.update(additions)
        for pattern, removals in REMOVE_RULES:
            if pattern.search(searchable):
                categories.difference_update(removals)
        genres = categories & GENRE_CATEGORIES
        if not genres:
            detail = f" (scraped genre: {scraped_genre or 'none'})"
            raise UserError(f"No genre classification for {relative}{detail}")
        for category in CATEGORY_ORDER:
            if category in categories:
                result[category].append(path)
    return result


def collection_line(path: Path) -> str:
    relative = path.relative_to(ROMS).as_posix()
    return f"%ROMPATH%/{relative}"


def update_setting(text: str, kind: str, name: str, value: str) -> str:
    pattern = re.compile(
        rf'^(?P<indent>\s*)<{re.escape(kind)}\s+name="{re.escape(name)}"\s+'
        rf'value="[^"]*"\s*/>\s*$',
        re.MULTILINE,
    )
    escaped_value = html.escape(value, quote=True)
    replacement = rf'\g<indent><{kind} name="{name}" value="{escaped_value}" />'
    updated, count = pattern.subn(replacement, text)
    if count > 1:
        raise UserError(f"Setting {name} occurs more than once")
    if count == 1:
        return updated
    suffix = "" if text.endswith("\n") else "\n"
    return text + suffix + f'<{kind} name="{name}" value="{escaped_value}" />\n'


def render_settings(original: str) -> str:
    updated = original
    for name, (kind, value) in SETTING_VALUES.items():
        updated = update_setting(updated, kind, name, value)
    return updated


def new_backup_dir() -> Path:
    stamp = dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S%z")
    path = BACKUPS / f"esde-collections-{stamp}"
    path.mkdir(parents=True, exist_ok=False)
    return path


def make_backup() -> Path:
    backup = new_backup_dir()
    shutil.copy2(SETTINGS, backup / "es_settings.xml")
    if COLLECTIONS.exists():
        shutil.copytree(COLLECTIONS, backup / "collections")
    (backup / "README.txt").write_text(
        "Backup made before configuring grouped ES-DE collections.\n"
        "Restore with configure-esde-collections.py rollback <this-directory>.\n",
        encoding="utf-8",
    )
    return backup


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".rp6-new")
    temporary.write_text(content, encoding="utf-8")
    os.replace(temporary, path)


def print_counts(groups: dict[str, list[Path]]) -> None:
    memberships = 0
    unique: set[Path] = set()
    for category in CATEGORY_ORDER:
        count = len(groups[category])
        memberships += count
        unique.update(groups[category])
        print(f"{category}: {count}")
    print(f"Logical entries: {len(unique)}")
    print(f"Collection memberships: {memberships}")


def setting_value(text: str, kind: str, name: str) -> str | None:
    match = re.search(
        rf'^\s*<{re.escape(kind)}\s+name="{re.escape(name)}"\s+value="([^"]*)"\s*/>\s*$',
        text,
        re.MULTILINE,
    )
    return html.unescape(match.group(1)) if match else None


def validate_installed(groups: dict[str, list[Path]]) -> tuple[bool, list[str]]:
    problems: list[str] = []
    if not SETTINGS.is_file():
        return False, ["settings file is missing"]
    settings_text = SETTINGS.read_text(encoding="utf-8", errors="replace")
    for name, (kind, expected) in SETTING_VALUES.items():
        actual = setting_value(settings_text, kind, name)
        if actual != expected:
            problems.append(f"setting {name} is not configured as expected")

    seen_genres: set[str] = set()
    for category in CATEGORY_ORDER:
        config = COLLECTIONS / f"custom-{category}.cfg"
        if not config.is_file():
            problems.append(f"collection file is missing: {category}")
            continue
        actual_lines = [
            line.strip()
            for line in config.read_text(encoding="utf-8", errors="replace").splitlines()
            if line.strip()
        ]
        expected_lines = [collection_line(path) for path in groups[category]]
        if actual_lines != expected_lines:
            problems.append(f"collection contents differ from classification: {category}")
        for line in actual_lines:
            if not line.startswith("%ROMPATH%/"):
                problems.append(f"collection has a non-portable path: {category}")
                continue
            if category in GENRE_CATEGORIES:
                seen_genres.add(line)
            target = ROMS / line.removeprefix("%ROMPATH%/")
            if not target.is_file():
                problems.append(f"collection has an unresolved entry: {category}")
    expected_genres = {collection_line(path) for paths in groups.values() for path in paths}
    if seen_genres != expected_genres:
        problems.append("one or more entries have no installed genre collection")
    return not problems, problems


def command_status() -> None:
    require_armada()
    groups = classify(logical_roms())
    print(f"ES-DE running: {'yes' if esde_running() else 'no'}")
    print_counts(groups)
    print(f"Settings present: {'yes' if SETTINGS.is_file() else 'no'}")
    print(f"Collections directory present: {'yes' if COLLECTIONS.is_dir() else 'no'}")
    valid, problems = validate_installed(groups)
    print(f"Installed configuration valid: {'yes' if valid else 'no'}")
    for problem in problems:
        print(f"Problem: {problem}")


def command_apply() -> None:
    ensure_ready_for_write()
    groups = classify(logical_roms())
    backup = make_backup()
    original_settings = SETTINGS.read_text(encoding="utf-8", errors="strict")
    atomic_write(SETTINGS, render_settings(original_settings))
    COLLECTIONS.mkdir(parents=True, exist_ok=True)
    for category in CATEGORY_ORDER:
        lines = [collection_line(path) for path in groups[category]]
        content = "".join(f"{line}\n" for line in lines)
        atomic_write(COLLECTIONS / f"custom-{category}.cfg", content)
    for category in LEGACY_COLLECTIONS:
        legacy = COLLECTIONS / f"custom-{category}.cfg"
        if legacy.is_file():
            legacy.unlink()
    print_counts(groups)
    print(f"Backup: {backup}")


def validate_backup(backup: Path) -> Path:
    backup = backup.expanduser().resolve()
    allowed_root = BACKUPS.resolve()
    try:
        backup.relative_to(allowed_root)
    except ValueError as exc:
        raise UserError(f"Backup must be inside {allowed_root}") from exc
    if not backup.is_dir() or not (backup / "es_settings.xml").is_file():
        raise UserError(f"Not a valid collection backup: {backup}")
    return backup


def command_rollback(backup_arg: str) -> None:
    ensure_ready_for_write()
    backup = validate_backup(Path(backup_arg))
    safety = make_backup()
    shutil.copy2(backup / "es_settings.xml", SETTINGS)
    if COLLECTIONS.exists():
        shutil.rmtree(COLLECTIONS)
    if (backup / "collections").is_dir():
        shutil.copytree(backup / "collections", COLLECTIONS)
    print(f"Restored: {backup}")
    print(f"Pre-rollback safety backup: {safety}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("status", help="show a read-only classification summary")
    subparsers.add_parser("apply", help="back up and apply grouped collections")
    rollback = subparsers.add_parser("rollback", help="restore a prior backup")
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
