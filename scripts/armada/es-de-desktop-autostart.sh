#!/usr/bin/bash
# Start the selected ES-DE desktop launcher automatically after KDE login.

set -euo pipefail

launcher=${HOME}/.local/share/applications/armada-es-de.desktop
launcher_wrapper=${HOME}/retroid-pocket-tools/es-de-desktop-autostart-launch.sh
autostart_dir=${HOME}/.config/autostart
autostart_entry=${autostart_dir}/armada-es-de.desktop
managed_marker='X-Retroid-Pocket-Managed=es-de-controller-autostart-v2'

usage() {
    echo "Usage: $0 {status|enable|disable}" >&2
    exit 2
}

is_legacy_managed_entry() {
    [[ -L ${autostart_entry} ]] &&
        [[ $(readlink -f -- "${autostart_entry}") == $(readlink -f -- "${launcher}") ]]
}

is_wrapper_managed_entry() {
    [[ -f ${autostart_entry} && ! -L ${autostart_entry} ]] &&
        grep -Fxq "${managed_marker}" "${autostart_entry}" &&
        grep -Fxq "Exec=${launcher_wrapper}" "${autostart_entry}"
}

check_device() {
    if [[ $(uname -m) != aarch64 ]] ||
       ! tr -d '\0' </proc/device-tree/model | grep -Fq 'Retroid Pocket 6'; then
        echo 'This helper is only for the inspected Retroid Pocket 6 Armada system.' >&2
        exit 1
    fi
    if [[ ${EUID} -eq 0 ]]; then
        echo 'Run this helper as the normal Armada user, not with sudo.' >&2
        exit 1
    fi
}

show_status() {
    check_device
    if [[ ! -f ${launcher} ]]; then
        echo "Launcher missing: ${launcher}"
        exit 1
    fi

    grep -m1 '^Exec=' "${launcher}" || true
    if is_wrapper_managed_entry; then
        echo 'KDE autostart: enabled (Xbox Series controller preflight)'
    elif is_legacy_managed_entry; then
        echo 'KDE autostart: enabled (legacy direct launcher)'
    elif [[ -e ${autostart_entry} || -L ${autostart_entry} ]]; then
        echo "KDE autostart: unmanaged entry present at ${autostart_entry}"
        exit 1
    else
        echo 'KDE autostart: disabled'
    fi
}

enable_autostart() {
    local temporary
    check_device
    [[ -f ${launcher} ]] || { echo "Launcher missing: ${launcher}" >&2; exit 1; }
    [[ -x ${launcher_wrapper} ]] || {
        echo "Controller-aware launcher missing or not executable: ${launcher_wrapper}" >&2
        exit 1
    }

    mkdir -p -- "${autostart_dir}"
    if [[ -e ${autostart_entry} || -L ${autostart_entry} ]]; then
        if is_wrapper_managed_entry; then
            echo 'KDE autostart is already enabled.'
            return
        fi
        if ! is_legacy_managed_entry; then
            echo "Refusing to replace unmanaged autostart entry: ${autostart_entry}" >&2
            exit 1
        fi
    fi

    temporary=${autostart_entry}.new.$$
    trap 'rm -f -- "${temporary}"' EXIT
    printf '%s\n' \
        '[Desktop Entry]' \
        'Type=Application' \
        'Name=ES-DE' \
        'Comment=Launch ES-DE after preparing the Pocket 6 controller' \
        "Exec=${launcher_wrapper}" \
        'Terminal=false' \
        "${managed_marker}" >"${temporary}"
    chmod 0644 "${temporary}"
    mv -T -- "${temporary}" "${autostart_entry}"
    trap - EXIT
    echo 'KDE autostart enabled. ES-DE will open after the next desktop login.'
    echo 'Exiting ES-DE will leave the KDE desktop running.'
}

disable_autostart() {
    check_device
    if [[ ! -e ${autostart_entry} && ! -L ${autostart_entry} ]]; then
        echo 'KDE autostart is already disabled.'
        return
    fi
    if ! is_wrapper_managed_entry && ! is_legacy_managed_entry; then
        echo "Refusing to remove unmanaged autostart entry: ${autostart_entry}" >&2
        exit 1
    fi

    rm -- "${autostart_entry}"
    rmdir --ignore-fail-on-non-empty "${autostart_dir}" 2>/dev/null || true
    echo 'KDE autostart disabled. Armada will continue to boot to the desktop.'
}

case ${1:-} in
    status) show_status ;;
    enable) enable_autostart ;;
    disable) disable_autostart ;;
    *) usage ;;
esac
