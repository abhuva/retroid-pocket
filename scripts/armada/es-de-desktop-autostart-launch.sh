#!/usr/bin/bash
# Prepare the Pocket 6 desktop controller target, then launch the selected ES-DE build.

set -euo pipefail

launcher=${HOME}/.local/share/applications/armada-es-de.desktop
service=org.shadowblip.InputPlumber
interface=org.shadowblip.Input.CompositeDevice
target=xbox-series
steam_command=/usr/bin/steam

if [[ $(uname -m) != aarch64 ]] ||
   ! tr -d '\0' </proc/device-tree/model | grep -Fq 'Retroid Pocket 6'; then
    echo 'This launcher is only for the inspected Retroid Pocket 6 Armada system.' >&2
    exit 1
fi
if [[ ${EUID} -eq 0 ]]; then
    echo 'Run this launcher as the normal Armada user, not with sudo.' >&2
    exit 1
fi
[[ -f ${launcher} ]] || { echo "Launcher missing: ${launcher}" >&2; exit 1; }

exec_line=$(grep -m1 '^Exec=' "${launcher}" || true)
application=${exec_line#Exec=}
if [[ -z ${exec_line} || ${application} != "${HOME}"/Applications/*.AppImage ||
      ${application} == *" "* || ${application} == *%* || ! -x ${application} ]]; then
    echo "Refusing unsupported ES-DE Exec value: ${application}" >&2
    exit 1
fi

controller_ready=0
for _ in {1..30}; do
    mapfile -t composites < <(
        busctl --system tree --list "${service}" 2>/dev/null |
            sed -n '\|^/org/shadowblip/InputPlumber/CompositeDevice[0-9]\+$|p'
    )
    for composite in "${composites[@]}"; do
        if busctl --system call "${service}" "${composite}" "${interface}" \
                SetTargetDevices as 2 "${target}" keyboard >/dev/null 2>&1; then
            controller_ready=1
        fi
    done
    [[ ${controller_ready} -eq 1 ]] && break
    sleep 0.5
done
if [[ ${controller_ready} -ne 1 ]]; then
    echo 'InputPlumber did not accept the Xbox Series target; leaving KDE available.' >&2
    exit 1
fi

controller_ready=0
for _ in {1..20}; do
    if grep -Fq 'Microsoft Xbox Series' /sys/class/input/js*/device/name 2>/dev/null; then
        controller_ready=1
        break
    fi
    sleep 0.5
done
if [[ ${controller_ready} -ne 1 ]]; then
    echo 'The Xbox Series virtual joystick did not appear; leaving KDE available.' >&2
    exit 1
fi

if [[ -x ${steam_command} ]] && ! pgrep -x steam >/dev/null 2>&1; then
    echo 'Starting Steam silently in the background.'
    nohup "${steam_command}" -silent >/dev/null 2>&1 &
fi

echo "Launching ${application} with the Xbox Series virtual controller ready."
exec "${application}"
