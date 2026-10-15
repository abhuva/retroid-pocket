#!/usr/bin/env python3
"""List locally installed Steam apps and usable Steam desktop shortcuts.

This helper deliberately reads only local installation manifests and desktop
launchers. It does not inspect Steam account data or the uninstalled library.
"""

from __future__ import annotations

import configparser
from pathlib import Path
import re
import xml.etree.ElementTree as ET


HOME = Path.home()
STEAM = HOME / ".local" / "share" / "Steam"


def manifest_value(text: str, key: str) -> str:
    match = re.search(rf'^\s*"{re.escape(key)}"\s+"([^"]*)"\s*$', text, re.M)
    return match.group(1) if match else ""


def steam_shortcuts() -> dict[str, list[tuple[Path, str, str]]]:
    result: dict[str, list[tuple[Path, str, str]]] = {}
    roots = (HOME / "Desktop", HOME / ".local" / "share" / "applications")
    app_id_pattern = re.compile(r"(?:rungameid/|-applaunch\s+)(\d+)", re.I)
    for root in roots:
        if not root.is_dir():
            continue
        for path in root.glob("*.desktop"):
            parser = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                parser.read(path, encoding="utf-8")
                entry = parser["Desktop Entry"]
            except (OSError, UnicodeError, KeyError, configparser.Error):
                continue
            command = entry.get("Exec", "")
            match = app_id_pattern.search(command)
            if not match:
                continue
            result.setdefault(match.group(1), []).append(
                (path, entry.get("Name", ""), command)
            )
    return result


def main() -> None:
    shortcuts = steam_shortcuts()
    print("appid\tname\tinstalled\tstateflags\tshortcut")
    for manifest in sorted(STEAM.glob("steamapps/appmanifest_*.acf")):
        text = manifest.read_text(encoding="utf-8", errors="replace")
        app_id = manifest_value(text, "appid")
        name = manifest_value(text, "name")
        install_dir = manifest_value(text, "installdir")
        state_flags = manifest_value(text, "StateFlags")
        installed = (STEAM / "steamapps" / "common" / install_dir).is_dir()
        launchers = shortcuts.get(app_id, [])
        launcher_text = "; ".join(str(item[0]) for item in launchers) or "-"
        print(f"{app_id}\t{name}\t{'yes' if installed else 'no'}\t{state_flags}\t{launcher_text}")
        for path, shortcut_name, command in launchers:
            print(f"  desktop\t{path}\t{shortcut_name}\t{command}")

    print("\nES-DE Steam system definitions:")
    systems_root = HOME / "retroid-pocket-build" / "es-de-3.5.0-collections-only" / "source" / "resources" / "systems"
    found = False
    for systems_file in systems_root.rglob("es_systems.xml"):
        try:
            root = ET.parse(systems_file).getroot()
        except (OSError, ET.ParseError):
            continue
        for system in root.findall(".//system"):
            if (system.findtext("name") or "").strip() != "steam":
                continue
            found = True
            print(f"source={systems_file}")
            for key in ("fullname", "path", "extension", "command", "platform"):
                print(f"  {key}={(system.findtext(key) or '').strip()}")
    if not found:
        print("  none")

    print("\nCurrent ES-DE Steam paths:")
    for path in (
        HOME / "ROMs" / "steam",
        HOME / "ES-DE" / "gamelists" / "steam",
        HOME / "ES-DE" / "downloaded_media" / "steam",
    ):
        print(f"  {path}: {'present' if path.exists() else 'missing'}")


if __name__ == "__main__":
    main()
