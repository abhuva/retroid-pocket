#!/usr/bin/bash
# Collect root-only ASoC/DAPM text diagnostics for the Retroid Pocket 6.
# This does not change audio controls, record audio, or modify system files.

set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
    echo "Run this collector through sudo." >&2
    exit 2
fi

model=$(tr -d '\0' </proc/device-tree/model)
if [[ ${model} != "Retroid Pocket 6" ]]; then
    echo "Refusing to run on unexpected model: ${model}" >&2
    exit 2
fi

source_user=${SUDO_USER:-armada}
source_home=$(getent passwd "${source_user}" | cut -d: -f6)
if [[ -z ${source_home} || ! -d ${source_home} ]]; then
    echo "Could not resolve the invoking user's home directory." >&2
    exit 2
fi

asoc_root=/sys/kernel/debug/asoc
if [[ ! -d ${asoc_root} ]]; then
    echo "ASoC debugfs is unavailable at ${asoc_root}." >&2
    exit 1
fi

timestamp=$(date +%Y%m%d-%H%M%S%z)
target=${source_home}/retroid-pocket-backups/rp6-dapm-${timestamp}
umask 077
install -d -m 0700 "${target}/files"

{
    printf 'collected_at=%s\n' "$(date --iso-8601=seconds)"
    printf 'model=%s\n' "${model}"
    if [[ -r /usr/lib/armada/version ]]; then
        printf 'armada_version=%s\n' "$(</usr/lib/armada/version)"
    fi
    printf 'kernel=%s\n' "$(uname -r)"
    sed -n 's/^\(NAME\|VERSION\|VERSION_ID\)=/os_\1=/p' /etc/os-release
} >"${target}/system.txt"

find "${asoc_root}" -maxdepth 6 \
    -printf '%y mode=%m owner=%u:%g size=%s %p\n' \
    >"${target}/asoc-layout.txt"

arecord -l >"${target}/arecord-list.txt" 2>&1 || true
cat /proc/asound/cards >"${target}/asound-cards.txt"
cat /proc/asound/pcm >"${target}/asound-pcm.txt"
amixer -c 0 contents >"${target}/amixer-contents.txt" 2>&1

while IFS= read -r -d '' source; do
    relative=${source#/}
    destination=${target}/files/${relative}
    install -d -m 0700 "$(dirname "${destination}")"
    if ! timeout 3 cat -- "${source}" >"${destination}" \
        2>"${destination}.stderr"; then
        printf 'read_failed=%s\n' "${source}" >>"${target}/read-failures.txt"
    fi
    if [[ ! -s ${destination}.stderr ]]; then
        rm -f -- "${destination}.stderr"
    fi
done < <(
    find "${asoc_root}" -maxdepth 6 -type f \
        \( -path '*/dapm/*' \
        -o -name components \
        -o -name dais \
        -o -name codecs \
        -o -name platforms \
        -o -name bias_level \) \
        -print0
)

chown -R "${source_user}:" "${target}"
printf 'DAPM diagnostics saved to %s\n' "${target}"
