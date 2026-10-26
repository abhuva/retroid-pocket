#!/usr/bin/env bash
# Toggle the managed Bluetooth-headphone connection from ES-DE or KDE.

set -Eeuo pipefail

unit=rp6-bluetooth-headphones.service
miracast_unit=rp6-miracast.service
manager=${HOME}/retroid-pocket-tools/launch-bluetooth-headphones.sh
config=${HOME}/.config/retroid-pocket/bluetooth-headphones.conf

fail() {
    echo "Bluetooth headphones: $*" >&2
    command -v notify-send >/dev/null 2>&1 &&
        notify-send "Bluetooth headphones" "$*" || true
    exit 1
}

if systemctl --user is-active --quiet "${miracast_unit}" 2>/dev/null; then
    fail "stop Screen Mirroring before changing the headphone route"
fi

if systemctl --user is-active --quiet "${unit}"; then
    systemctl --user stop "${unit}" || fail "could not stop the headphone manager"
    exit 0
fi

[[ -x ${manager} ]] || fail "the headphone manager is missing or not executable"
[[ -r ${config} ]] || fail "the managed headset configuration is missing"
command -v bluetoothctl >/dev/null || fail "Bluetooth control is not available"
command -v pactl >/dev/null || fail "PipeWire/PulseAudio control is not available"

systemctl --user reset-failed "${unit}" >/dev/null 2>&1 || true
for _ in {1..20}; do
    [[ $(systemctl --user show "${unit}" -p LoadState --value 2>/dev/null || true) == not-found ]] && break
    sleep 0.1
done

systemd-run --user --unit="${unit%.service}" --collect --quiet "${manager}" ||
    fail "could not start the headphone manager"

command -v notify-send >/dev/null 2>&1 &&
    notify-send "Bluetooth headphones" "Connecting; ES-DE will remain available." || true
