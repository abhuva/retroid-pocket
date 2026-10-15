#!/usr/bin/bash
# Switch the Armada ES-DE desktop entry between official and collection-only builds.

set -euo pipefail

desktop_entry=${HOME}/.local/share/applications/armada-es-de.desktop
official_app=${HOME}/Applications/ES-DE.AppImage
custom_app=${HOME}/Applications/ES-DE-collections-only.AppImage
backup_root=${HOME}/retroid-pocket-backups

usage() {
    echo "Usage: $0 {status|activate|official|rollback BACKUP_DIRECTORY}" >&2
    exit 2
}

check_device() {
    if [[ $(uname -m) != aarch64 ]] ||
       ! tr -d '\0' </proc/device-tree/model | grep -Fq 'Retroid Pocket 6'; then
        echo 'This helper is only for the inspected Retroid Pocket 6 Armada system.' >&2
        exit 1
    fi
}

show_status() {
    check_device
    if [[ ! -f ${desktop_entry} ]]; then
        echo "Desktop entry missing: ${desktop_entry}" >&2
        exit 1
    fi
    grep -m1 '^Exec=' "${desktop_entry}"
    [[ -x ${official_app} ]] && echo 'Official AppImage: present' || echo 'Official AppImage: missing'
    [[ -x ${custom_app} ]] && echo 'Collection-only AppImage: present' || echo 'Collection-only AppImage: missing'
}

make_backup() {
    local timestamp backup
    timestamp=$(date +%Y%m%d-%H%M%S%z)
    backup=${backup_root}/esde-launcher-${timestamp}
    mkdir -p "${backup}"
    cp -a -- "${desktop_entry}" "${backup}/armada-es-de.desktop"
    printf '%s\n' "${backup}"
}

set_launcher() {
    local target=$1
    local backup temporary
    check_device
    [[ -f ${desktop_entry} ]] || { echo "Desktop entry missing: ${desktop_entry}" >&2; exit 1; }
    [[ -x ${target} ]] || { echo "Target AppImage missing or not executable: ${target}" >&2; exit 1; }
    backup=$(make_backup)
    temporary=$(mktemp "${desktop_entry}.XXXXXX")
    trap 'rm -f -- "${temporary}"' EXIT
    awk -v target="${target}" '
        BEGIN { replaced = 0 }
        /^Exec=/ { print "Exec=" target; replaced = 1; next }
        { print }
        END { if (!replaced) exit 3 }
    ' "${desktop_entry}" >"${temporary}"
    chmod --reference="${desktop_entry}" "${temporary}"
    mv -f -- "${temporary}" "${desktop_entry}"
    trap - EXIT
    update-desktop-database "${HOME}/.local/share/applications" 2>/dev/null || true
    echo "Launcher: ${target}"
    echo "Backup: ${backup}"
}

rollback() {
    local backup=$1
    check_device
    backup=$(realpath -e -- "${backup}")
    case ${backup} in
        "${backup_root}"/esde-launcher-*) ;;
        *) echo "Backup must be an ES-DE launcher backup inside ${backup_root}" >&2; exit 1 ;;
    esac
    [[ -f ${backup}/armada-es-de.desktop ]] || { echo 'Backup desktop entry is missing.' >&2; exit 1; }
    make_backup >/dev/null
    cp -a -- "${backup}/armada-es-de.desktop" "${desktop_entry}"
    update-desktop-database "${HOME}/.local/share/applications" 2>/dev/null || true
    echo "Restored: ${backup}"
}

case ${1:-} in
    status) show_status ;;
    activate) set_launcher "${custom_app}" ;;
    official) set_launcher "${official_app}" ;;
    rollback) [[ $# -eq 2 ]] || usage; rollback "$2" ;;
    *) usage ;;
esac
