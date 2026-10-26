#!/usr/bin/bash
# Launch one PS3 disc image in the isolated RPCS3 installation and keep ES-DE waiting.

set -euo pipefail

app=${HOME}/Applications/RPCS3.AppImage
portable_home=${app}.home
profile=${portable_home}/.config/rpcs3/input_configs/global/RP6.yml
game=${1:-}
lock=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/rp6-rpcs3-launch.lock

if [[ $(uname -m) != aarch64 ]] || \
   ! tr -d '\0' </proc/device-tree/model | grep -Fq 'Retroid Pocket 6'; then
    echo "This launcher is only intended for the inspected ARM64 Retroid Pocket 6." >&2
    exit 1
fi
if [[ ! -x ${app} ]]; then
    echo "RPCS3 AppImage is missing or not executable: ${app}" >&2
    exit 1
fi
if [[ ! -f ${profile} ]]; then
    echo "RPCS3 controller profile is missing: ${profile}" >&2
    exit 1
fi
if [[ -z ${game} || ! -f ${game} ]]; then
    echo "PS3 image is missing: ${game:-<no path supplied>}" >&2
    exit 1
fi

export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
if [[ ${game} == "${HOME}/ROMs/ps3/Skyrim.iso" || \
      ${game} == "${HOME}/ROMs/ps3/Dark Souls II.iso" ]]; then
    # Native Wayland leaves the KDE panel exposed with RPCS3's OpenGL backend.
    # XCB lets KWin honor RPCS3's own fullscreen request without resizing the
    # game surface after OpenGL has initialized. Dark Souls II begins with the
    # same Pocket 6 OpenGL/fullscreen baseline as Skyrim.
    export QT_QPA_PLATFORM=xcb
else
    export QT_QPA_PLATFORM=wayland
    export WAYLAND_DISPLAY=${WAYLAND_DISPLAY:-wayland-0}
fi

exec 9>"${lock}"
if ! flock -n 9; then
    echo "Another RPCS3 launch is already active." >&2
    exit 1
fi

# RPCS3 remains the foreground process. When its in-game Exit Game action
# closes it, this process ends and ES-DE automatically resumes.
exec "${app}" --no-gui --fullscreen --input-config RP6 "${game}"
