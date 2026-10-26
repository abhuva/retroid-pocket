#!/usr/bin/env bash
# Keep one configured Bluetooth headset connected and selected for game audio.

set -Eeuo pipefail

config=${RP6_BLUETOOTH_CONFIG:-${HOME}/.config/retroid-pocket/bluetooth-headphones.conf}
miracast_unit=rp6-miracast.service
cast_sink_prefix=gnome_network_displays_
poll_seconds=2
retry_seconds=10
fallback_sink=
target_sink=
connected_once=0
next_retry=0

notify() {
    local message=$1
    command -v notify-send >/dev/null 2>&1 &&
        notify-send "Bluetooth headphones" "${message}" || true
}

fail() {
    echo "Bluetooth headphones: $*" >&2
    notify "$*"
    exit 1
}

sink_exists() {
    local name=$1
    pactl list short sinks |
        awk -v wanted="${name}" '$2 == wanted { found = 1 } END { exit !found }'
}

find_target_sink() {
    local prefix=$1
    pactl list short sinks |
        awk -v wanted="${prefix}" 'index($2, wanted) == 1 { print $2; exit }'
}

find_speaker_sink() {
    pactl list short sinks |
        awk '$2 ~ /HiFi__Speaker__sink$/ { print $2; exit }'
}

find_non_bluetooth_sink() {
    pactl list short sinks |
        awk -v cast="${cast_sink_prefix}" '
            $2 !~ /^bluez_output\./ && index($2, cast) != 1 { print $2; exit }
        '
}

miracast_active() {
    systemctl --user is-active --quiet "${miracast_unit}" 2>/dev/null ||
        pactl list short sinks |
            awk -v prefix="${cast_sink_prefix}" 'index($2, prefix) == 1 { found = 1 } END { exit !found }'
}

headset_connected() {
    bluetoothctl info "${device_address}" 2>/dev/null |
        grep -Fq $'\tConnected: yes'
}

move_inputs_to_sink() {
    local sink_name=$1
    local sink_id input_id current_id rest

    sink_id=$(pactl list short sinks |
        awk -v wanted="${sink_name}" '$2 == wanted { print $1; exit }')
    [[ -n ${sink_id} ]] || return 1

    while read -r input_id current_id rest; do
        [[ -n ${input_id} ]] || continue
        [[ ${current_id} == "${sink_id}" ]] && continue
        pactl move-sink-input "${input_id}" "${sink_name}" || true
    done < <(pactl list short sink-inputs)
}

choose_fallback_sink() {
    local configured=$1

    if [[ -n ${configured} && ${configured} != bluez_output.* &&
          ${configured} != "${cast_sink_prefix}"* ]] && sink_exists "${configured}"; then
        printf '%s\n' "${configured}"
        return
    fi

    find_speaker_sink || find_non_bluetooth_sink
}

route_to_headset() {
    local sink_name=$1
    miracast_active && return 0
    if [[ $(pactl get-default-sink 2>/dev/null || true) != "${sink_name}" ]]; then
        pactl set-default-sink "${sink_name}"
    fi
    move_inputs_to_sink "${sink_name}"
}

connect_headset() {
    local card_name sink_name

    bluetoothctl power on >/dev/null 2>&1 || return 1
    if ! headset_connected; then
        timeout 15 bluetoothctl connect "${device_address}" >/dev/null 2>&1 || return 1
    fi

    card_name="bluez_card.${device_token}"
    for _ in {1..20}; do
        if pactl list short cards | awk -v wanted="${card_name}" '$2 == wanted { found = 1 } END { exit !found }'; then
            break
        fi
        sleep 0.5
    done
    pactl set-card-profile "${card_name}" a2dp-sink >/dev/null 2>&1 || return 1

    for _ in {1..20}; do
        sink_name=$(find_target_sink "bluez_output.${device_token}")
        if [[ -n ${sink_name} ]]; then
            target_sink=${sink_name}
            route_to_headset "${target_sink}"
            return 0
        fi
        sleep 0.5
    done
    return 1
}

restore_audio() {
    if miracast_active; then
        # Leave an active cast untouched. Its manager owns audio restoration.
        return
    fi
    if [[ -n ${fallback_sink} ]] && sink_exists "${fallback_sink}"; then
        pactl set-default-sink "${fallback_sink}" || true
        move_inputs_to_sink "${fallback_sink}" || true
    fi
    bluetoothctl disconnect "${device_address}" >/dev/null 2>&1 || true
    notify "Disconnected; the previous audio output was restored."
}

command -v bluetoothctl >/dev/null || fail "Bluetooth control is not available"
command -v pactl >/dev/null || fail "PipeWire/PulseAudio control is not available"
command -v systemctl >/dev/null || fail "systemd user services are not available"
[[ -r ${config} ]] || fail "the managed headset configuration is missing"

device_address=$(sed -n 's/^device_address=//p' "${config}" | tail -n 1)
if [[ ! ${device_address} =~ ^([[:xdigit:]]{2}:){5}[[:xdigit:]]{2}$ ]]; then
    fail "the configured Bluetooth address is invalid"
fi
device_address=${device_address^^}
device_token=${device_address//:/_}

bluetoothctl info "${device_address}" >/dev/null 2>&1 ||
    fail "the configured headphones are no longer paired"

current_sink=$(pactl get-default-sink 2>/dev/null || true)
fallback_sink=$(choose_fallback_sink "${current_sink}")
[[ -n ${fallback_sink} ]] || fail "could not find an audio output to restore later"

trap restore_audio EXIT
trap 'exit 130' INT
trap 'exit 0' TERM HUP

if connect_headset; then
    connected_once=1
    notify "Connected in stereo mode; game audio will use the headphones."
else
    notify "Headphones are unavailable; waiting and retrying in the background."
    next_retry=$(( $(date +%s) + retry_seconds ))
fi

while :; do
    if miracast_active; then
        sleep "${poll_seconds}"
        continue
    fi

    target_sink=$(find_target_sink "bluez_output.${device_token}")
    if headset_connected && [[ -n ${target_sink} ]]; then
        route_to_headset "${target_sink}"
        if (( ! connected_once )); then
            connected_once=1
            notify "Reconnected in stereo mode; game audio is using the headphones."
        fi
    else
        connected_once=0
        now=$(date +%s)
        if (( now >= next_retry )); then
            if connect_headset; then
                connected_once=1
                notify "Reconnected in stereo mode; game audio is using the headphones."
            fi
            next_retry=$(( now + retry_seconds ))
        fi
    fi
    sleep "${poll_seconds}"
done
