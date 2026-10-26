#!/usr/bin/python3
"""Close Vita3K cleanly when Select+Start is pressed on the RP6 controller."""

from __future__ import annotations

import glob
import os
import select
import struct
import subprocess
import sys
import time
from pathlib import Path

EV_KEY = 1
BTN_SELECT = 314
BTN_START = 315
EVENT = struct.Struct("@llHHi")
CONTROLLER_NAMES = (
    "Microsoft Xbox Series S|X Controller",
    "Microsoft Xbox Series X Controller",
)
PLUGIN_NAME = "rp6-vita3k-controller-exit"


def find_controller_event() -> Path | None:
    for sys_event in sorted(glob.glob("/sys/class/input/event*")):
        try:
            name = (Path(sys_event) / "device/name").read_text().strip()
        except OSError:
            continue
        if name not in CONTROLLER_NAMES:
            continue
        device = Path("/dev/input") / Path(sys_event).name
        if os.access(device, os.R_OK):
            return device
    return None


def close_vita3k(script: Path) -> bool:
    common = [
        "gdbus", "call", "--session", "--dest", "org.kde.KWin",
        "--object-path", "/Scripting",
    ]
    subprocess.run(
        common + ["--method", "org.kde.kwin.Scripting.unloadScript", PLUGIN_NAME],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    loaded = subprocess.run(
        common + [
            "--method", "org.kde.kwin.Scripting.loadScript",
            str(script), PLUGIN_NAME,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if loaded.returncode != 0:
        return False
    started = subprocess.run(
        common + ["--method", "org.kde.kwin.Scripting.start"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return started.returncode == 0


def monitor(script: Path) -> int:
    pressed: set[int] = set()
    while True:
        device = find_controller_event()
        if device is None:
            time.sleep(1)
            continue
        try:
            with device.open("rb", buffering=0) as stream:
                while True:
                    ready, _, _ = select.select([stream], [], [], 1)
                    if not ready:
                        continue
                    data = stream.read(EVENT.size * 32)
                    if not data:
                        break
                    for offset in range(0, len(data) - EVENT.size + 1, EVENT.size):
                        _, _, event_type, code, value = EVENT.unpack_from(data, offset)
                        if event_type != EV_KEY or code not in (BTN_SELECT, BTN_START):
                            continue
                        if value:
                            pressed.add(code)
                        else:
                            pressed.discard(code)
                        if BTN_SELECT in pressed and BTN_START in pressed:
                            return 0 if close_vita3k(script) else 1
        except (OSError, ValueError):
            time.sleep(1)


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {Path(sys.argv[0]).name} KWIN_SCRIPT", file=sys.stderr)
        return 2
    script = Path(sys.argv[1]).expanduser().resolve()
    if not script.is_file():
        print(f"KWin close helper is missing: {script}", file=sys.stderr)
        return 2
    return monitor(script)


if __name__ == "__main__":
    raise SystemExit(main())
