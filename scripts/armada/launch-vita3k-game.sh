#!/usr/bin/bash
# Launch one installed Vita3K title on the inspected Retroid Pocket 6.

set -euo pipefail

app=${HOME}/Applications/Vita3K-aarch64.AppImage
vita_fs=${HOME}/.local/share/Vita3K/Vita3K
title_id=${1:-}
lock=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/rp6-vita3k-launch.lock
exit_guard=${HOME}/retroid-pocket-tools/vita3k-controller-exit.py
close_script=${HOME}/retroid-pocket-tools/close-vita3k-window.js
exit_plugin=rp6-vita3k-controller-exit

if [[ $(uname -m) != aarch64 ]] || \
   ! tr -d '\0' </proc/device-tree/model | grep -Fq 'Retroid Pocket 6'; then
    echo "This launcher is only intended for the inspected ARM64 Retroid Pocket 6." >&2
    exit 1
fi
if [[ ! -x ${app} ]]; then
    echo "Vita3K AppImage is missing or not executable: ${app}" >&2
    exit 1
fi
if [[ ! ${title_id} =~ ^[A-Za-z0-9_-]+$ ]] || \
   [[ ! -f ${vita_fs}/ux0/app/${title_id}/eboot.bin ]]; then
    echo "Installed Vita title is missing: ${title_id:-<no title ID supplied>}" >&2
    exit 1
fi

export QT_QPA_PLATFORM=xcb
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}

exec 9>"${lock}"
if ! flock -n 9; then
    echo "Another Vita3K launch is already active." >&2
    exit 1
fi

# The Qt frontend is required on Armada. Vita3K's current SDL frontend chooses
# Wayland but does not enable VK_KHR_wayland_surface, while its forced-X11 path
# stalls during SDL window creation. Qt/XCB selects Turnip and runs correctly.
guard_pid=
cleanup() {
    if [[ -n ${guard_pid} ]]; then
        kill "${guard_pid}" >/dev/null 2>&1 || true
        wait "${guard_pid}" >/dev/null 2>&1 || true
    fi
    gdbus call --session --dest org.kde.KWin --object-path /Scripting \
        --method org.kde.kwin.Scripting.unloadScript \
        "${exit_plugin}" >/dev/null 2>&1 || true
}
trap cleanup EXIT INT TERM

if [[ -x ${exit_guard} && -r ${close_script} ]]; then
    "${exit_guard}" "${close_script}" &
    guard_pid=$!
fi

"${app}" --keep-config --frontend qt --fullscreen --installed-path "${title_id}"
