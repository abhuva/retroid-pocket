#!/usr/bin/bash
# Reversible user-level Pocket 6 microphone prototype for Armada.
# This does not record audio. The `apply` command only exposes a PipeWire source.

set -euo pipefail

config_dir=${HOME}/.config/pipewire/pipewire.conf.d
config_file=${config_dir}/90-rp6-microphone.conf

show_status() {
    echo "Microphone config:"
    if [[ -f ${config_file} ]]; then
        echo "installed at ${config_file}"
    else
        echo "not installed"
    fi
    echo
    echo "PipeWire sources:"
    pactl list short sources || true
    echo
    echo "Relevant mixer controls:"
    for id in 110 124 34 48 130 101 41 135 226 186 93; do
        amixer -c 0 cget "numid=${id}" || true
    done
}

route_internal() {
    # Route DEC0 from the internal digital microphone, following Armada PR #432.
    amixer -q -c 0 cset numid=130 off
    amixer -q -c 0 cset numid=34 off
    amixer -q -c 0 cset numid=226 8
    amixer -q -c 0 cset numid=41 on
    amixer -q -c 0 cset numid=135 on
    amixer -q -c 0 cset numid=186 on
    amixer -q -c 0 cset numid=101 0
    amixer -q -c 0 cset numid=93 100
}

restore_baseline_mixer() {
    # Exact values captured before the first Pocket 6 prototype on 2026-10-14.
    amixer -q -c 0 cset numid=124 0
    amixer -q -c 0 cset numid=34 off
    amixer -q -c 0 cset numid=48 10
    amixer -q -c 0 cset numid=130 off
    amixer -q -c 0 cset numid=101 0
    amixer -q -c 0 cset numid=41 off
    amixer -q -c 0 cset numid=135 off
    amixer -q -c 0 cset numid=226 0
    amixer -q -c 0 cset numid=186 off
    amixer -q -c 0 cset numid=93 84
}

restart_audio() {
    systemctl --user restart pipewire.service pipewire-pulse.service
    systemctl --user restart wireplumber.service
    sleep 2
}

rollback() {
    rm -f -- "${config_file}"
    rmdir --ignore-fail-on-non-empty "${config_dir}" 2>/dev/null || true
    restore_baseline_mixer
    restart_audio
    echo "Pocket 6 microphone prototype removed and baseline mixer restored."
}

apply() {
    if [[ ${RP6_EXPERIMENTAL_ODIN_ROUTE:-0} != 1 ]]; then
        echo "Refusing to apply: the Odin 2 route produced zero samples and ALSA EIO on this RP6." >&2
        echo "Collect the stock Android mixer path before another test, or explicitly set" >&2
        echo "RP6_EXPERIMENTAL_ODIN_ROUTE=1 for a supervised reversible experiment." >&2
        exit 1
    fi
    install -d -m 0700 "${config_dir}"
    install -m 0600 /dev/stdin "${config_file}" <<'EOF'
context.objects = [
    { factory = adapter
        args = {
            factory.name           = api.alsa.pcm.source
            node.name              = "alsa_input.platform-sound.rp6_internal_mic"
            node.description       = "Retroid Pocket 6 Internal Microphone"
            media.class            = "Audio/Source"
            api.alsa.path          = "hw:0,2"
            api.alsa.period-size   = 1920
            api.alsa.headroom      = 0
            api.alsa.disable-mmap  = false
            api.alsa.disable-batch = false
            audio.format           = "S16LE"
            audio.rate             = 48000
            audio.channels         = 2
            audio.position         = "FL,FR"
        }
    }
]
EOF
    route_internal
    restart_audio

    if ! systemctl --user is-active --quiet pipewire.service wireplumber.service; then
        echo "Audio services did not restart cleanly; rolling back." >&2
        rollback
        exit 1
    fi
    if ! pactl list short sources | grep -Fq rp6_internal_mic; then
        echo "The microphone source did not appear; rolling back." >&2
        rollback
        exit 1
    fi
    for attempt in {1..8}; do
        if pactl list short sinks | grep -Fq alsa_output.platform-sound; then
            break
        fi
        sleep 1
    done
    if ! pactl list short sinks | grep -Fq alsa_output.platform-sound; then
        echo "The hardware playback sinks did not recover; rolling back." >&2
        rollback
        exit 1
    fi
    echo "Prototype source created. No audio has been recorded."
    pactl list short sources
}

case "${1:-status}" in
    status)
        show_status
        ;;
    apply)
        apply
        ;;
    rollback)
        rollback
        ;;
    *)
        echo "Usage: $0 {status|apply|rollback}" >&2
        exit 2
        ;;
esac
