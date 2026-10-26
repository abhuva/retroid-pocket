#!/usr/bin/env bash
# Launch GNOME Network Displays and follow its Miracast audio sink.

set -Eeuo pipefail

app_id=org.gnome.NetworkDisplays
cast_sink_prefix=gnome_network_displays_
poll_seconds=0.5
original_sink=
fallback_sink=
cast_sink=
audio_routed=0
focus_applied=0
focus_script=${HOME}/retroid-pocket-tools/focus-esde-after-miracast.js
focus_plugin=rp6MiracastReturnToEsde

fail() {
    echo "Screen mirroring: $*" >&2
    exit 1
}

sink_exists() {
    local name=$1
    pactl list short sinks | awk -v wanted="${name}" '$2 == wanted { found = 1 } END { exit !found }'
}

find_cast_sink() {
    pactl list short sinks |
        awk -v prefix="${cast_sink_prefix}" 'index($2, prefix) == 1 { print $2; exit }'
}

choose_fallback_sink() {
    local configured=$1

    if [[ -n ${configured} && ${configured} != "${cast_sink_prefix}"* ]] && sink_exists "${configured}"; then
        printf '%s\n' "${configured}"
        return
    fi

    pactl list short sinks |
        awk -v prefix="${cast_sink_prefix}" '
            index($2, prefix) != 1 && $2 ~ /Speaker/ { print $2; exit }
        '
}

move_inputs_to_sink() {
    local sink_name=$1
    local sink_id input_id

    sink_id=$(pactl list short sinks | awk -v wanted="${sink_name}" '$2 == wanted { print $1; exit }')
    [[ -n ${sink_id} ]] || return 0

    while read -r input_id; do
        [[ -n ${input_id} ]] || continue
        pactl move-sink-input "${input_id}" "${sink_name}" || true
    done < <(
        pactl list short sink-inputs |
            awk -v wanted="${sink_id}" '$2 != wanted { print $1 }'
    )
}

restore_audio() {
    if [[ -n ${fallback_sink} ]] && sink_exists "${fallback_sink}"; then
        pactl set-default-sink "${fallback_sink}" || true
        if [[ -n ${cast_sink} ]] && sink_exists "${cast_sink}"; then
            local cast_id input_id
            cast_id=$(pactl list short sinks | awk -v wanted="${cast_sink}" '$2 == wanted { print $1; exit }')
            while read -r input_id; do
                [[ -n ${input_id} ]] || continue
                pactl move-sink-input "${input_id}" "${fallback_sink}" || true
            done < <(
                pactl list short sink-inputs |
                    awk -v wanted="${cast_id}" '$2 == wanted { print $1 }'
            )
        fi
    fi
    audio_routed=0
    cast_sink=
    focus_applied=0
}

focus_esde() {
    [[ -r ${focus_script} ]] || return 0
    command -v gdbus >/dev/null 2>&1 || return 0
    gdbus call --session --dest org.kde.KWin --object-path /Scripting \
        --method org.kde.kwin.Scripting.unloadScript \
        "${focus_plugin}" >/dev/null 2>&1 || true
    if gdbus call --session --dest org.kde.KWin --object-path /Scripting \
            --method org.kde.kwin.Scripting.loadScript \
            "${focus_script}" "${focus_plugin}" >/dev/null 2>&1; then
        gdbus call --session --dest org.kde.KWin --object-path /Scripting \
            --method org.kde.kwin.Scripting.start >/dev/null 2>&1 || true
        sleep 1
        gdbus call --session --dest org.kde.KWin --object-path /Scripting \
            --method org.kde.kwin.Scripting.unloadScript \
            "${focus_plugin}" >/dev/null 2>&1 || true
    fi
}

app_is_running() {
    flatpak ps --columns=application 2>/dev/null | grep -Fxq "${app_id}"
}

command -v flatpak >/dev/null || fail "Flatpak is not available"
command -v pactl >/dev/null || fail "PipeWire/PulseAudio control is not available"
flatpak info --user "${app_id}" >/dev/null 2>&1 ||
    fail "${app_id} is not installed for this user"

original_sink=$(pactl get-default-sink 2>/dev/null || true)
fallback_sink=$(choose_fallback_sink "${original_sink}")
[[ -n ${fallback_sink} ]] || fail "could not find a non-Miracast fallback audio sink"

trap restore_audio EXIT
trap 'exit 130' INT
trap 'exit 143' TERM HUP

# Flatpak applications are single-instance. If Network Displays is already
# open, this activates its existing window; otherwise it starts a new one.
flatpak run "${app_id}" &
launcher_pid=$!

for _ in {1..40}; do
    if app_is_running; then
        break
    fi
    if ! kill -0 "${launcher_pid}" 2>/dev/null; then
        wait "${launcher_pid}" || fail "Network Displays failed to start"
    fi
    sleep "${poll_seconds}"
done
app_is_running || fail "Network Displays did not start"

while app_is_running; do
    detected_sink=$(find_cast_sink)
    if [[ -n ${detected_sink} ]]; then
        cast_sink=${detected_sink}
        pactl set-default-sink "${cast_sink}"
        move_inputs_to_sink "${cast_sink}"
        audio_routed=1
        if (( ! focus_applied )); then
            focus_esde
            focus_applied=1
        fi
    elif (( audio_routed )); then
        restore_audio
    fi
    sleep "${poll_seconds}"
done

wait "${launcher_pid}" 2>/dev/null || true
