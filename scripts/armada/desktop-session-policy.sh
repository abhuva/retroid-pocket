#!/usr/bin/bash
# Apply or remove the local Armada desktop-first boot policy.
# Run on the Retroid Pocket 6 as: sudo ./desktop-session-policy.sh <command>

set -euo pipefail

dropin_dir=/etc/systemd/system/armada-session-default.service.d
dropin_file=${dropin_dir}/90-retroid-pocket-policy.conf
session_control=/usr/libexec/armada/session-control

require_root() {
    if [[ ${EUID} -ne 0 ]]; then
        echo "Run this command with sudo." >&2
        exit 1
    fi
}

show_status() {
    echo "Armada boot-session service:"
    systemctl is-enabled armada-session-default.service || true
    systemctl cat armada-session-default.service
    echo
    echo "Current SDDM override:"
    if [[ -f /etc/sddm.conf.d/zz-steamos-autologin.conf ]]; then
        sed -n '1,40p' /etc/sddm.conf.d/zz-steamos-autologin.conf
    else
        echo "not present"
    fi
}

apply_desktop() {
    require_root
    install -d -m 0755 "${dropin_dir}"
    install -m 0644 /dev/stdin "${dropin_file}" <<'EOF'
[Service]
ExecStart=
ExecStart=/usr/libexec/armada/session-control default-desktop
EOF
    systemctl daemon-reload
    systemd-analyze verify armada-session-default.service
    "${session_control}" default-desktop
    echo "Desktop-first policy installed. It will take effect on the next boot."
}

apply_last_selected() {
    require_root
    systemctl disable armada-session-default.service
    rm -f -- "${dropin_file}"
    rmdir --ignore-fail-on-non-empty "${dropin_dir}" 2>/dev/null || true
    systemctl daemon-reload
    echo "The last selected SDDM session will now persist across boots."
}

restore_gaming_default() {
    require_root
    rm -f -- "${dropin_file}"
    rmdir --ignore-fail-on-non-empty "${dropin_dir}" 2>/dev/null || true
    systemctl enable armada-session-default.service
    systemctl daemon-reload
    "${session_control}" default-gamemode
    echo "Armada's original Gaming Mode-first policy has been restored."
}

case "${1:-status}" in
    status)
        show_status
        ;;
    desktop)
        apply_desktop
        ;;
    last-selected)
        apply_last_selected
        ;;
    gaming)
        restore_gaming_default
        ;;
    *)
        echo "Usage: $0 {status|desktop|last-selected|gaming}" >&2
        exit 2
        ;;
esac
