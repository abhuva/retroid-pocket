#!/usr/bin/bash
# Reversible Retroid Pocket 6 internal-microphone experiment for Armada.
#
# The route is derived from stock Android's handset-mic path. The direct-test
# command records only to /dev/shm, prints numeric level statistics, deletes the
# sample, restores the verified baseline controls, and restarts the audio stack.

set -euo pipefail

card=0
pcm=hw:0,2
config_dir=${HOME}/.config/pipewire/pipewire.conf.d
config_file=${config_dir}/90-rp6-microphone.conf
service_dir=${HOME}/.config/systemd/user
service_file=${service_dir}/rp6-microphone-route.service
sample=

relevant_controls=(
    "MultiMedia3 Mixer TX_CODEC_DMA_TX_3"
    "TX_AIF1_CAP Mixer DEC0"
    "TX DEC0 MUX"
    "TX SMIC MUX0"
    "DEC0 MODE"
    "TX_DEC0 Volume"
    "DMIC6 Switch"
    "DMIC7 Switch"
    "DMIC6_MIXER Switch"
    "DMIC7_MIXER Switch"
    "DMIC8_MIXER Switch"
)

usage() {
    cat >&2 <<'EOF'
Usage:
  rp6-microphone-prototype.sh status
  rp6-microphone-prototype.sh route BACKUP_DIR
  rp6-microphone-prototype.sh activate BACKUP_DIR
  rp6-microphone-prototype.sh baseline BACKUP_DIR
  RP6_MIC_CAPTURE_APPROVED=1 rp6-microphone-prototype.sh direct-test BACKUP_DIR [SECONDS]
  RP6_MIC_CAPTURE_APPROVED=1 rp6-microphone-prototype.sh matrix-test BACKUP_DIR [SECONDS]
  RP6_MIC_CAPTURE_APPROVED=1 rp6-microphone-prototype.sh pipewire-test [SECONDS]
  rp6-microphone-prototype.sh install BACKUP_DIR
  rp6-microphone-prototype.sh remove BACKUP_DIR

BACKUP_DIR must contain an alsa-state file created with:
  alsactl -f BACKUP_DIR/alsa-state store 0
EOF
    exit 2
}

require_backup() {
    backup_dir=${1:?BACKUP_DIR is required}
    backup_state=${backup_dir}/alsa-state
    if [[ ! -f ${backup_state} ]]; then
        echo "Missing ALSA snapshot: ${backup_state}" >&2
        exit 2
    fi
}

show_status() {
    echo "Managed PipeWire source:"
    if [[ -f ${config_file} ]]; then
        echo "installed at ${config_file}"
    else
        echo "not installed"
    fi
    if systemctl --user is-enabled --quiet rp6-microphone-route.service 2>/dev/null; then
        echo "route service enabled"
    else
        echo "route service not enabled"
    fi
    echo
    echo "ALSA capture devices:"
    arecord -l || true
    echo
    echo "PipeWire sources:"
    pactl list short sources || true
    echo
    echo "Pocket 6 capture controls:"
    local control
    local control_id
    for control in "${relevant_controls[@]}"; do
        if control_id=$(resolve_control "${control}"); then
            amixer -c "${card}" cget "numid=${control_id}"
        fi
    done
}

resolve_control() {
    local control=$1
    local matches
    local count
    matches=$(amixer -c "${card}" controls | grep -F "iface=MIXER,name='${control}'" || true)
    count=$(grep -c . <<<"${matches}" || true)
    if [[ ${count} -ne 1 ]]; then
        echo "Expected one live ALSA control named '${control}', found ${count}." >&2
        return 1
    fi
    matches=${matches%%,*}
    printf '%s\n' "${matches#numid=}"
}

set_control() {
    local control=$1
    local value=$2
    local control_id
    control_id=$(resolve_control "${control}")
    echo "Set ${control} = ${value}"
    amixer -q -c "${card}" cset "numid=${control_id}" "${value}"
}

route_internal() {
    # Stock Android handset-mic: DEC0 <- SWR_MIC10, fed by DMIC6/DMIC7.
    # Linux exposes the SoundWire port connection separately from its DAPM
    # mixer gates. Android maps only DMIC6 to SWRM_TX3_CH3, while enabling both
    # DMIC6 and DMIC7 mixer gates; do not invent a second DMIC7 port mapping.
    set_control "TX_AIF1_CAP Mixer DEC0" on
    set_control "TX DEC0 MUX" SWR_MIC
    set_control "TX SMIC MUX0" SWR_MIC10
    set_control "DMIC6 Switch" on
    set_control "DMIC7 Switch" off
    set_control "DMIC6_MIXER Switch" on
    set_control "DMIC7_MIXER Switch" on
    set_control "DEC0 MODE" ADC_DEFAULT
    # Preserve the measured Linux baseline gain for the first test.
    set_control "TX_DEC0 Volume" 84
}

route_baseline() {
    # Exact values observed immediately before the 2026-10-15 RP6 test.
    set_control "TX_AIF1_CAP Mixer DEC0" off
    set_control "TX DEC0 MUX" MSM_DMIC
    set_control "TX SMIC MUX0" ZERO
    set_control "DMIC6 Switch" off
    set_control "DMIC7 Switch" off
    set_control "DMIC6_MIXER Switch" off
    set_control "DMIC7_MIXER Switch" off
    set_control "DMIC8_MIXER Switch" off
    set_control "DEC0 MODE" ADC_DEFAULT
    set_control "TX_DEC0 Volume" 84
}

stop_audio() {
    systemctl --user stop wireplumber.service pipewire-pulse.service \
        pipewire-pulse.socket pipewire.service pipewire.socket || true
}

start_audio() {
    systemctl --user start pipewire.socket pipewire-pulse.socket pipewire.service \
        pipewire-pulse.service wireplumber.service
    sleep 2
}

rollback() {
    require_backup "$1"
    stop_audio
    route_baseline
    start_audio
    echo "Restored the verified ALSA baseline; snapshot retained at ${backup_state}"
}

apply_baseline() {
    require_backup "$1"
    route_baseline
    echo "Restored the verified ALSA baseline; snapshot retained at ${backup_state}"
}

apply_route() {
    require_backup "$1"
    if ! route_internal; then
        echo "Route application failed; restoring the verified baseline." >&2
        stop_audio
        route_baseline || true
        start_audio || true
        exit 1
    fi
    echo "Pocket 6 handset-mic route applied. No audio was recorded."
}

activate_route() {
    require_backup "$1"
    # A fresh boot can display the requested mixer values without activating
    # the codec/DAPM path. Cycle through baseline after PipeWire is ready so
    # the kernel observes real transitions for every route gate.
    route_baseline
    route_internal
    echo "Pocket 6 handset-mic route cycled and activated. No audio was recorded."
}

direct_test() {
    require_backup "$1"
    local seconds=${2:-4}
    if [[ ${RP6_MIC_CAPTURE_APPROVED:-0} != 1 ]]; then
        echo "Refusing to capture without RP6_MIC_CAPTURE_APPROVED=1." >&2
        exit 2
    fi
    if [[ ! ${seconds} =~ ^[1-9][0-9]*$ ]] || (( seconds > 15 )); then
        echo "SECONDS must be an integer from 1 through 15." >&2
        exit 2
    fi

    sample=/dev/shm/rp6-microphone-test-${$}.raw
    local capture_rc=0
    cleanup() {
        local cleanup_rc=$?
        rm -f -- "${sample}"
        route_baseline || true
        start_audio || true
        if (( cleanup_rc != 0 )); then
            echo "Test failed; temporary sample deleted and baseline restoration attempted." >&2
        else
            echo "Temporary sample deleted; baseline ALSA state restored."
        fi
    }
    trap cleanup EXIT INT TERM

    stop_audio
    route_internal
    echo "Capturing ${seconds} seconds from ${pcm} into volatile memory..."
    set +e
    timeout "$((seconds + 6))s" arecord -q -D "${pcm}" \
        -t raw -f S16_LE -r 48000 -c 2 -d "${seconds}" "${sample}"
    capture_rc=$?
    set -e

    if (( capture_rc != 0 )); then
        echo "arecord exited with status ${capture_rc}." >&2
        exit "${capture_rc}"
    fi

    python3 - "${sample}" <<'PY'
import array
import math
import os
import sys

path = sys.argv[1]
samples = array.array("h")
with open(path, "rb") as stream:
    samples.fromfile(stream, os.path.getsize(path) // samples.itemsize)
if sys.byteorder != "little":
    samples.byteswap()
if not samples:
    print("capture_bytes=0 samples=0 peak=0 rms=0.00 nonzero_samples=0")
    raise SystemExit(3)
squares = sum(value * value for value in samples)
nonzero = sum(value != 0 for value in samples)
tail = samples[-(48000 * 2):]
tail_squares = sum(value * value for value in tail)
tail_nonzero = sum(value != 0 for value in tail)
print(
    f"capture_bytes={os.path.getsize(path)} samples={len(samples)} "
    f"peak={max(map(abs, samples))} rms={math.sqrt(squares / len(samples)):.2f} "
    f"nonzero_samples={nonzero} "
    f"tail_peak={max(map(abs, tail))} "
    f"tail_rms={math.sqrt(tail_squares / len(tail)):.2f} "
    f"tail_nonzero_samples={tail_nonzero}"
)
if nonzero == 0 or tail_nonzero == 0:
    raise SystemExit(4)
PY
}

matrix_test() {
    require_backup "$1"
    local seconds=${2:-6}
    if [[ ${RP6_MIC_CAPTURE_APPROVED:-0} != 1 ]]; then
        echo "Refusing to capture without RP6_MIC_CAPTURE_APPROVED=1." >&2
        exit 2
    fi
    if [[ ! ${seconds} =~ ^[1-9][0-9]*$ ]] || (( seconds > 15 )); then
        echo "SECONDS must be an integer from 1 through 15." >&2
        exit 2
    fi

    local variants=(
        "p6_m6m7:off:on:on:off"
        "p6_m6:off:on:off:off"
        "p6_m7:off:off:on:off"
        "p6_m8:off:off:off:on"
        "p6_m6m8:off:on:off:on"
        "p6_m7m8:off:off:on:on"
        "p6_m6m7m8:off:on:on:on"
        "p6p7_m7m8:on:off:on:on"
        "p6p7_m6m7m8:on:on:on:on"
    )
    local variant name port7 mixer6 mixer7 mixer8 capture_rc

    cleanup_matrix() {
        local cleanup_rc=$?
        [[ -z ${sample} ]] || rm -f -- "${sample}"
        route_baseline || true
        start_audio || true
        if (( cleanup_rc != 0 )); then
            echo "Matrix failed; temporary sample deleted and baseline restoration attempted." >&2
        else
            echo "Matrix complete; temporary samples deleted and baseline ALSA state restored."
        fi
    }
    trap cleanup_matrix EXIT INT TERM

    stop_audio
    for variant in "${variants[@]}"; do
        IFS=: read -r name port7 mixer6 mixer7 mixer8 <<<"${variant}"
        sample=/dev/shm/rp6-microphone-matrix-${name}-${$}.raw
        route_baseline
        set_control "TX_AIF1_CAP Mixer DEC0" on
        set_control "TX DEC0 MUX" SWR_MIC
        set_control "TX SMIC MUX0" SWR_MIC10
        set_control "DMIC6 Switch" on
        set_control "DMIC7 Switch" "${port7}"
        set_control "DMIC6_MIXER Switch" "${mixer6}"
        set_control "DMIC7_MIXER Switch" "${mixer7}"
        set_control "DMIC8_MIXER Switch" "${mixer8}"
        set_control "DEC0 MODE" ADC_DEFAULT
        set_control "TX_DEC0 Volume" 84

        echo "MATRIX_BEGIN name=${name} port6=on port7=${port7} mixer6=${mixer6} mixer7=${mixer7} mixer8=${mixer8} seconds=${seconds}"
        set +e
        timeout "$((seconds + 6))s" arecord -q -D "${pcm}" \
            -t raw -f S16_LE -r 48000 -c 2 -d "${seconds}" "${sample}"
        capture_rc=$?
        set -e
        if (( capture_rc != 0 )); then
            echo "MATRIX_RESULT name=${name} arecord_status=${capture_rc}"
            rm -f -- "${sample}"
            sample=
            continue
        fi

        python3 - "${sample}" "${name}" <<'PY'
import array
import math
import os
import sys

path, name = sys.argv[1:]
samples = array.array("h")
with open(path, "rb") as stream:
    samples.fromfile(stream, os.path.getsize(path) // samples.itemsize)
if sys.byteorder != "little":
    samples.byteswap()

def stats(values):
    if not values:
        return 0, 0.0, 0
    peak = max(map(abs, values))
    rms = math.sqrt(sum(value * value for value in values) / len(values))
    nonzero = sum(value != 0 for value in values)
    return peak, rms, nonzero

peak, rms, nonzero = stats(samples)
tail = samples[-(48000 * 2):]
tail_peak, tail_rms, tail_nonzero = stats(tail)
second_nonzero = []
for offset in range(0, len(samples), 48000 * 2):
    _, _, value = stats(samples[offset:offset + 48000 * 2])
    second_nonzero.append(value)
print(
    f"MATRIX_RESULT name={name} bytes={os.path.getsize(path)} "
    f"samples={len(samples)} peak={peak} rms={rms:.2f} nonzero={nonzero} "
    f"tail_peak={tail_peak} tail_rms={tail_rms:.2f} "
    f"tail_nonzero={tail_nonzero} per_second_nonzero={','.join(map(str, second_nonzero))}"
)
PY
        rm -f -- "${sample}"
        sample=
    done
}

pipewire_test() {
    local seconds=${1:-4}
    if [[ ${RP6_MIC_CAPTURE_APPROVED:-0} != 1 ]]; then
        echo "Refusing to capture without RP6_MIC_CAPTURE_APPROVED=1." >&2
        exit 2
    fi
    if [[ ! ${seconds} =~ ^[1-9][0-9]*$ ]] || (( seconds > 15 )); then
        echo "SECONDS must be an integer from 1 through 15." >&2
        exit 2
    fi
    if ! pactl list short sources | grep -Fq rp6_internal_mic; then
        echo "The managed PipeWire microphone source is not available." >&2
        exit 1
    fi

    sample=/dev/shm/rp6-pipewire-microphone-test-${$}.raw
    cleanup_pipewire_test() {
        local cleanup_rc=$?
        rm -f -- "${sample}"
        if (( cleanup_rc != 0 )); then
            echo "PipeWire test failed; temporary sample deleted." >&2
        else
            echo "Temporary PipeWire sample deleted."
        fi
    }
    trap cleanup_pipewire_test EXIT INT TERM

    echo "Capturing ${seconds} seconds from the managed PipeWire source into volatile memory..."
    set +e
    timeout "${seconds}s" parec --raw \
        --device=alsa_input.platform-sound.rp6_internal_mic \
        --format=s16le --rate=48000 --channels=2 >"${sample}"
    local capture_rc=$?
    set -e
    if [[ ${capture_rc} -ne 0 && ${capture_rc} -ne 124 ]]; then
        echo "parec exited with status ${capture_rc}." >&2
        exit "${capture_rc}"
    fi

    python3 - "${sample}" <<'PY'
import array
import math
import os
import sys

path = sys.argv[1]
samples = array.array("h")
with open(path, "rb") as stream:
    samples.fromfile(stream, os.path.getsize(path) // samples.itemsize)
if sys.byteorder != "little":
    samples.byteswap()
if not samples:
    print("capture_bytes=0 samples=0 peak=0 rms=0.00 nonzero_samples=0")
    raise SystemExit(3)
squares = sum(value * value for value in samples)
nonzero = sum(value != 0 for value in samples)
tail = samples[-(48000 * 2):]
tail_squares = sum(value * value for value in tail)
tail_nonzero = sum(value != 0 for value in tail)
print(
    f"capture_bytes={os.path.getsize(path)} samples={len(samples)} "
    f"peak={max(map(abs, samples))} rms={math.sqrt(squares / len(samples)):.2f} "
    f"nonzero_samples={nonzero} "
    f"tail_peak={max(map(abs, tail))} "
    f"tail_rms={math.sqrt(tail_squares / len(tail)):.2f} "
    f"tail_nonzero_samples={tail_nonzero}"
)
if nonzero == 0 or tail_nonzero == 0:
    raise SystemExit(4)
PY
}

write_pipewire_source() {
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
            # This Qualcomm DSP capture PCM works with ALSA read/write but can
            # deliver an initial burst followed by zeros through mmap.
            api.alsa.disable-mmap  = true
            api.alsa.disable-batch = false
            audio.format           = "S16LE"
            audio.rate             = 48000
            audio.channels         = 2
            audio.position         = "FL,FR"
        }
    }
]
EOF
}

write_route_service() {
    local backup=$1
    install -d -m 0700 "${service_dir}"
    install -m 0600 /dev/stdin "${service_file}" <<EOF
[Unit]
Description=Retroid Pocket 6 internal microphone route
Wants=pipewire.service pipewire-pulse.service wireplumber.service
After=pipewire.service pipewire-pulse.service wireplumber.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=%h/retroid-pocket-tools/rp6-microphone-prototype.sh activate ${backup}
ExecStop=%h/retroid-pocket-tools/rp6-microphone-prototype.sh baseline ${backup}

[Install]
WantedBy=default.target
EOF
}

install_source() {
    require_backup "$1"
    if [[ ${RP6_EXPERIMENTAL_UNVERIFIED_ROUTE:-0} != 1 ]]; then
        echo "Refusing to install: sustained tests produce only a fixed startup transient." >&2
        echo "A source audit rejected the earlier device-tree port-mismatch theory." >&2
        echo "The DMIC6/7/8 DAPM-gate translation has not yet passed direct capture." >&2
        echo "Do not persist this mixer-only prototype as a working microphone fix." >&2
        exit 1
    fi
    write_pipewire_source
    write_route_service "${backup_dir}"
    systemctl --user daemon-reload
    systemctl --user enable rp6-microphone-route.service
    restart_audio
    if ! systemctl --user restart rp6-microphone-route.service; then
        echo "The route service failed to start; removing the prototype." >&2
        remove_source "${backup_dir}"
        exit 1
    fi

    if ! systemctl --user is-active --quiet pipewire.service wireplumber.service; then
        echo "Audio services did not restart cleanly; removing the prototype." >&2
        remove_source "${backup_dir}"
        exit 1
    fi
    if ! pactl list short sources | grep -Fq rp6_internal_mic; then
        echo "The microphone source did not appear; removing the prototype." >&2
        remove_source "${backup_dir}"
        exit 1
    fi
    if ! pactl list short sinks | grep -Fq alsa_output.platform-sound; then
        echo "The hardware playback sinks did not recover; removing the prototype." >&2
        remove_source "${backup_dir}"
        exit 1
    fi
    echo "Pocket 6 microphone source installed and route service enabled."
    pactl list short sources
}

remove_source() {
    require_backup "$1"
    rm -f -- "${config_file}"
    rmdir --ignore-fail-on-non-empty "${config_dir}" 2>/dev/null || true
    systemctl --user disable --now rp6-microphone-route.service 2>/dev/null || true
    rm -f -- "${service_file}"
    systemctl --user daemon-reload
    route_baseline
    restart_audio
    echo "Pocket 6 microphone source removed and verified baseline restored."
}

restart_audio() {
    systemctl --user restart pipewire.service pipewire-pulse.service wireplumber.service
    sleep 2
}

case "${1:-status}" in
    status)
        show_status
        ;;
    route)
        [[ $# -eq 2 ]] || usage
        apply_route "$2"
        ;;
    activate)
        [[ $# -eq 2 ]] || usage
        activate_route "$2"
        ;;
    baseline)
        [[ $# -eq 2 ]] || usage
        apply_baseline "$2"
        ;;
    direct-test)
        [[ $# -ge 2 && $# -le 3 ]] || usage
        direct_test "$2" "${3:-4}"
        ;;
    matrix-test)
        [[ $# -ge 2 && $# -le 3 ]] || usage
        matrix_test "$2" "${3:-6}"
        ;;
    pipewire-test)
        [[ $# -le 2 ]] || usage
        pipewire_test "${2:-4}"
        ;;
    install)
        [[ $# -eq 2 ]] || usage
        install_source "$2"
        ;;
    remove)
        [[ $# -eq 2 ]] || usage
        remove_source "$2"
        ;;
    *)
        usage
        ;;
esac
