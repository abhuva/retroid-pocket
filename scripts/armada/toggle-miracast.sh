#!/usr/bin/env bash
# Start Miracast in the background, or stop the active Miracast session.

set -Eeuo pipefail

app_id=org.gnome.NetworkDisplays
unit=rp6-miracast.service
manager=${HOME}/retroid-pocket-tools/launch-miracast.sh

fail() {
    echo "Screen mirroring: $*" >&2
    command -v notify-send >/dev/null 2>&1 && notify-send "Screen mirroring" "$*"
    exit 1
}

app_is_running() {
    flatpak ps --columns=application 2>/dev/null | grep -Fxq "${app_id}"
}

if app_is_running || systemctl --user is-active --quiet "${unit}"; then
    flatpak kill "${app_id}" >/dev/null 2>&1 || true
    systemctl --user stop "${unit}" >/dev/null 2>&1 || true
    command -v notify-send >/dev/null 2>&1 &&
        notify-send "Screen mirroring" "Stopped; audio returned to the Retroid."
    exit 0
fi

[[ -x ${manager} ]] || fail "the Miracast manager is missing or not executable"
flatpak info --user "${app_id}" >/dev/null 2>&1 || fail "GNOME Network Displays is not installed"

systemctl --user reset-failed "${unit}" >/dev/null 2>&1 || true
for _ in {1..20}; do
    [[ $(systemctl --user show "${unit}" -p LoadState --value 2>/dev/null || true) == not-found ]] && break
    sleep 0.1
done

systemd-run --user --unit="${unit%.service}" --collect --quiet "${manager}" ||
    fail "could not start the Miracast manager"

command -v notify-send >/dev/null 2>&1 &&
    notify-send "Screen mirroring" "Select the television; ES-DE will return when connected."
