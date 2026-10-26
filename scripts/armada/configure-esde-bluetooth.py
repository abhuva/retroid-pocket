#!/usr/bin/env python3
"""Install or roll back the Pocket 6 Bluetooth-headphone frontend toggle."""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET


HOME = Path.home()
SOURCE = Path(__file__).resolve().parent
TOOLS = HOME / "retroid-pocket-tools"
BACKUPS = HOME / "retroid-pocket-backups"
SYSTEMS = HOME / "ES-DE" / "custom_systems" / "es_systems.xml"
SETTINGS = HOME / "ES-DE" / "settings" / "es_settings.xml"
COLLECTION = HOME / "ES-DE" / "collections" / "custom-Settings.cfg"
MARKER = HOME / "ROMs" / "tools" / "Bluetooth Headphones.bluetooth"
GAMELIST = HOME / "ES-DE" / "gamelists" / "bluetooth" / "gamelist.xml"
COVER = (
    HOME
    / "ES-DE"
    / "downloaded_media"
    / "bluetooth"
    / "covers"
    / "Bluetooth Headphones.svg"
)
MANAGER = TOOLS / "launch-bluetooth-headphones.sh"
TOGGLE = TOOLS / "toggle-bluetooth-headphones.sh"
DESKTOP = HOME / ".local" / "share" / "applications" / "armada-bluetooth-headphones.desktop"
CONFIG = HOME / ".config" / "retroid-pocket" / "bluetooth-headphones.conf"
COLLECTION_MANAGER = TOOLS / "configure-esde-collections.py"
INSTALLER = TOOLS / "configure-esde-bluetooth.py"
COLLECTION_NAME = "Settings"
COLLECTION_ENTRY = "%ROMPATH%/tools/Bluetooth Headphones.bluetooth"
SYSTEM_NAME = "bluetooth"
UNIT = "rp6-bluetooth-headphones.service"

MANAGED_PATHS = (
    SYSTEMS,
    SETTINGS,
    COLLECTION,
    MARKER,
    GAMELIST,
    COVER,
    MANAGER,
    TOGGLE,
    DESKTOP,
    CONFIG,
    COLLECTION_MANAGER,
    INSTALLER,
)


class UserError(RuntimeError):
    pass


def require_armada() -> None:
    model = Path("/proc/device-tree/model")
    detected = model.read_bytes().replace(b"\0", b"").decode(errors="replace") if model.exists() else ""
    if "Retroid Pocket 6" not in detected:
        raise UserError("This helper is only intended for the inspected Retroid Pocket 6")
    if os.geteuid() == 0:
        raise UserError("Run this helper as the normal Armada user, not with sudo")


def esde_running() -> bool:
    return subprocess.run(
        ["pgrep", "-x", "es-de"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    ).returncode == 0


def unit_active() -> bool:
    return subprocess.run(
        ["systemctl", "--user", "is-active", "--quiet", UNIT],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ).returncode == 0


def run_bluetoothctl(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bluetoothctl", *args],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
        timeout=15,
    )


def paired_audio_devices() -> list[tuple[str, str, bool]]:
    try:
        result = run_bluetoothctl("devices", "Paired")
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        raise UserError(f"Could not query paired Bluetooth devices: {exc}") from exc
    if result.returncode != 0:
        raise UserError("Could not query paired Bluetooth devices")

    devices: list[tuple[str, str, bool]] = []
    for line in result.stdout.splitlines():
        match = re.match(r"^Device\s+([0-9A-Fa-f:]{17})\s+(.+)$", line.strip())
        if not match:
            continue
        address, alias = match.groups()
        try:
            info = run_bluetoothctl("info", address)
        except subprocess.TimeoutExpired:
            continue
        if info.returncode != 0:
            continue
        is_audio = "UUID: Audio Sink" in info.stdout or "Icon: audio-headset" in info.stdout
        if not is_audio:
            continue
        connected = bool(re.search(r"^\s*Connected:\s+yes\s*$", info.stdout, re.MULTILINE))
        devices.append((address.upper(), alias.strip(), connected))
    return devices


def choose_device(device_name: str | None) -> tuple[str, str]:
    devices = paired_audio_devices()
    if device_name:
        matches = [item for item in devices if item[1].casefold() == device_name.casefold()]
    else:
        connected = [item for item in devices if item[2]]
        matches = connected if len(connected) == 1 else devices
    if len(matches) == 1:
        return matches[0][0], matches[0][1]
    aliases = ", ".join(sorted({item[1] for item in devices})) or "none"
    if device_name:
        raise UserError(
            f"Expected one paired audio device named {device_name!r}; paired audio aliases: {aliases}"
        )
    raise UserError(
        "Could not select exactly one paired audio device; rerun apply with "
        f"--device-name. Paired audio aliases: {aliases}"
    )


def configured_address() -> str | None:
    if not CONFIG.is_file():
        return None
    for line in CONFIG.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("device_address="):
            address = line.removeprefix("device_address=").strip().upper()
            if re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}", address):
                return address
    return None


def configured_device_status() -> tuple[bool, str]:
    address = configured_address()
    if not address:
        return False, "not configured"
    try:
        result = run_bluetoothctl("info", address)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False, "Bluetooth query failed"
    if result.returncode != 0:
        return False, "configured device is not paired"
    alias_match = re.search(r"^\s*Alias:\s+(.+)$", result.stdout, re.MULTILINE)
    alias = alias_match.group(1).strip() if alias_match else "paired audio device"
    connected = bool(re.search(r"^\s*Connected:\s+yes\s*$", result.stdout, re.MULTILINE))
    return True, f"{alias} ({'connected' if connected else 'disconnected'})"


def atomic_write(path: Path, content: str, mode: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".rp6-new")
    temporary.write_text(content, encoding="utf-8")
    if mode is not None:
        temporary.chmod(mode)
    os.replace(temporary, path)


def source_file(name: str) -> Path:
    path = SOURCE / name
    if not path.is_file():
        raise UserError(f"Required source file is missing: {path}")
    return path


def new_backup_dir(label: str) -> Path:
    stamp = dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S%z")
    path = BACKUPS / f"esde-bluetooth-{label}-{stamp}"
    path.mkdir(parents=True, exist_ok=False)
    return path


def make_backup(label: str) -> Path:
    backup = new_backup_dir(label)
    manifest: list[dict[str, str | bool]] = []
    for index, target in enumerate(MANAGED_PATHS):
        item: dict[str, str | bool] = {"target": str(target), "existed": target.is_file()}
        if target.is_file():
            saved = f"file-{index:02d}"
            shutil.copy2(target, backup / saved)
            item["saved"] = saved
        manifest.append(item)
    (backup / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    (backup / "README.txt").write_text(
        "Backup made before changing the Armada Bluetooth-headphone/ES-DE integration.\n"
        "Restore with configure-esde-bluetooth.py rollback <this-directory>.\n",
        encoding="utf-8",
    )
    return backup


def update_collection_setting(text: str) -> str:
    pattern = re.compile(
        r'^(?P<indent>\s*)<string\s+name="CollectionSystemsCustom"\s+value="([^"]*)"\s*/>\s*$',
        re.MULTILINE,
    )
    match = pattern.search(text)
    if not match:
        raise UserError("CollectionSystemsCustom is missing from ES-DE settings")
    values = [value for value in html.unescape(match.group(2)).split(",") if value]
    if COLLECTION_NAME not in values:
        values.append(COLLECTION_NAME)
    replacement = (
        f'{match.group("indent")}<string name="CollectionSystemsCustom" '
        f'value="{html.escape(",".join(values), quote=True)}" />'
    )
    return text[: match.start()] + replacement + text[match.end() :]


def update_collection(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if COLLECTION_ENTRY not in lines:
        lines.append(COLLECTION_ENTRY)
    lines.sort(key=str.casefold)
    return "".join(f"{line}\n" for line in lines)


def install_system() -> None:
    try:
        tree = ET.parse(SYSTEMS)
    except (OSError, ET.ParseError) as exc:
        raise UserError(f"Could not parse {SYSTEMS}: {exc}") from exc
    root = tree.getroot()
    matches = [system for system in root.findall("system") if system.findtext("name") == SYSTEM_NAME]
    if matches:
        raise UserError("A Bluetooth tools system already exists")

    system = ET.SubElement(root, "system")
    values = (
        ("name", SYSTEM_NAME),
        ("fullname", "Bluetooth Headphones"),
        ("path", "%ROMPATH%/tools"),
        ("extension", ".bluetooth"),
    )
    for tag, value in values:
        ET.SubElement(system, tag).text = value
    command = ET.SubElement(system, "command", {"label": "Bluetooth Headphones"})
    command.text = "/var/home/armada/retroid-pocket-tools/toggle-bluetooth-headphones.sh"
    ET.SubElement(system, "platform").text = "pc"
    ET.SubElement(system, "theme").text = "ports"

    ET.indent(tree, space="    ")
    temporary = SYSTEMS.with_name(SYSTEMS.name + ".rp6-new")
    tree.write(temporary, encoding="utf-8", xml_declaration=True)
    os.replace(temporary, SYSTEMS)


def expected_gamelist() -> str:
    root = ET.Element("gameList")
    game = ET.SubElement(root, "game")
    fields = (
        ("path", "./Bluetooth Headphones.bluetooth"),
        ("name", "Bluetooth Headphones"),
        (
            "desc",
            "Connect the paired Bluetooth headphones in stereo mode and keep game audio routed "
            "to them. Select again to disconnect and restore the previous output. Stop Screen "
            "Mirroring before changing this route.",
        ),
        ("genre", "Settings"),
        ("players", "1"),
        ("nomultiscrape", "true"),
    )
    for tag, value in fields:
        ET.SubElement(game, tag).text = value
    ET.indent(root, space="\t")
    return '<?xml version="1.0"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def system_is_installed() -> bool:
    if not SYSTEMS.is_file():
        return False
    try:
        root = ET.parse(SYSTEMS).getroot()
    except (OSError, ET.ParseError):
        return False
    return any(system.findtext("name") == SYSTEM_NAME for system in root.findall("system"))


def collection_setting_has_settings() -> bool:
    if not SETTINGS.is_file():
        return False
    text = SETTINGS.read_text(encoding="utf-8", errors="replace")
    match = re.search(
        r'<string\s+name="CollectionSystemsCustom"\s+value="([^"]*)"\s*/>', text
    )
    return bool(
        match and COLLECTION_NAME in html.unescape(match.group(1)).split(",")
    )


def collection_has_entry() -> bool:
    if not COLLECTION.is_file():
        return False
    lines = {line.strip() for line in COLLECTION.read_text(encoding="utf-8").splitlines()}
    return COLLECTION_ENTRY in lines


def command_status() -> None:
    require_armada()
    device_ok, device_description = configured_device_status()
    checks = {
        "headphone manager": MANAGER.is_file() and os.access(MANAGER, os.X_OK),
        "background toggle": TOGGLE.is_file() and os.access(TOGGLE, os.X_OK),
        "managed device configuration": device_ok,
        "KDE application launcher": DESKTOP.is_file(),
        "ES-DE Bluetooth tools system": system_is_installed(),
        "ES-DE Settings collection enabled": collection_setting_has_settings(),
        "ES-DE Settings collection entry": collection_has_entry(),
        "ES-DE launcher marker": MARKER.is_file(),
        "ES-DE launcher metadata": GAMELIST.is_file()
        and GAMELIST.read_text(encoding="utf-8", errors="replace") == expected_gamelist(),
        "ES-DE launcher artwork": COVER.is_file(),
        "manual collection helper supports Bluetooth utility": COLLECTION_MANAGER.is_file()
        and '"tools": {".bluetooth", ".miracast"}'
        in COLLECTION_MANAGER.read_text(encoding="utf-8", errors="replace"),
    }
    print(f"ES-DE running: {'yes' if esde_running() else 'no'}")
    print(f"Headphone manager active: {'yes' if unit_active() else 'no'}")
    print(f"Configured device: {device_description}")
    for label, okay in checks.items():
        print(f"{label}: {'yes' if okay else 'no'}")
    print(f"Integration complete: {'yes' if all(checks.values()) else 'no'}")


def command_apply(device_name: str | None) -> None:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before applying the Bluetooth integration")
    if not SYSTEMS.is_file() or not SETTINGS.is_file():
        raise UserError("The expected ES-DE custom system/settings files are missing")
    if system_is_installed():
        raise UserError("The ES-DE Bluetooth tools system is already installed")

    address, alias = choose_device(device_name)
    sources = {
        MANAGER: source_file("launch-bluetooth-headphones.sh"),
        TOGGLE: source_file("toggle-bluetooth-headphones.sh"),
        DESKTOP: source_file("armada-bluetooth-headphones.desktop"),
        COVER: source_file("rp6-grid-theme/rp6-assets/bluetooth-headphones.svg"),
        COLLECTION_MANAGER: source_file("configure-esde-collections.py"),
        INSTALLER: source_file("configure-esde-bluetooth.py"),
    }
    backup = make_backup("apply")

    for target, source in sources.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.resolve() != target.resolve():
            shutil.copy2(source, target)
    MANAGER.chmod(0o755)
    TOGGLE.chmod(0o755)
    DESKTOP.chmod(0o644)
    COVER.chmod(0o644)
    COLLECTION_MANAGER.chmod(0o755)
    INSTALLER.chmod(0o755)

    atomic_write(CONFIG, f"device_address={address}\n", 0o600)
    atomic_write(
        MARKER,
        "Armada Bluetooth-headphone launcher marker; contains no game payload.\n",
        0o644,
    )
    atomic_write(GAMELIST, expected_gamelist(), 0o644)
    existing_collection = COLLECTION.read_text(encoding="utf-8") if COLLECTION.is_file() else ""
    atomic_write(COLLECTION, update_collection(existing_collection), 0o644)
    settings_text = SETTINGS.read_text(encoding="utf-8", errors="strict")
    atomic_write(SETTINGS, update_collection_setting(settings_text))
    install_system()

    print(f"Backup: {backup}")
    print(f"Bluetooth-headphone launcher installed for paired device: {alias}")


def validate_backup(path: Path) -> Path:
    path = path.expanduser().resolve()
    try:
        path.relative_to(BACKUPS.resolve())
    except ValueError as exc:
        raise UserError(f"Backup must be inside {BACKUPS}") from exc
    if not path.is_dir() or not (path / "manifest.json").is_file():
        raise UserError(f"Not a valid Bluetooth integration backup: {path}")
    return path


def restore_backup(backup: Path) -> None:
    manifest = json.loads((backup / "manifest.json").read_text(encoding="utf-8"))
    allowed = {str(path) for path in MANAGED_PATHS}
    for item in manifest:
        target = Path(item["target"])
        if str(target) not in allowed:
            raise UserError(f"Backup contains an unexpected target: {target}")
        if item["existed"]:
            saved = backup / item["saved"]
            if not saved.is_file():
                raise UserError(f"Backup payload is missing: {saved}")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(saved, target)
        elif target.is_file():
            target.unlink()


def command_rollback(backup_arg: str) -> None:
    require_armada()
    if esde_running():
        raise UserError("ES-DE is running; exit it before rolling back the Bluetooth integration")
    backup = validate_backup(Path(backup_arg))
    safety = make_backup("pre-rollback")
    if unit_active():
        subprocess.run(["systemctl", "--user", "stop", UNIT], check=False)
    restore_backup(backup)
    print(f"Restored: {backup}")
    print(f"Pre-rollback safety backup: {safety}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("status", help="show integration status without changing anything")
    apply_parser = subparsers.add_parser("apply", help="back up and install the Bluetooth toggle")
    apply_parser.add_argument(
        "--device-name",
        help="exact paired Bluetooth alias; optional when only one audio device is paired/connected",
    )
    rollback = subparsers.add_parser("rollback", help="restore a prior integration backup")
    rollback.add_argument("backup")
    args = parser.parse_args()
    try:
        if args.command == "status":
            command_status()
        elif args.command == "apply":
            command_apply(args.device_name)
        else:
            command_rollback(args.backup)
    except (OSError, UserError, json.JSONDecodeError, subprocess.TimeoutExpired) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
