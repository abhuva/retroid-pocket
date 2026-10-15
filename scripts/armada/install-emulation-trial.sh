#!/usr/bin/bash
# Install the pinned ARM64 ES-DE and ARMSX2 trial in the Armada user's home.

set -euo pipefail

if [[ $(uname -m) != aarch64 ]]; then
    echo "This installer is only for the inspected ARM64 Armada system." >&2
    exit 1
fi
if ! tr -d '\0' </proc/device-tree/model | grep -Fq 'Retroid Pocket 6'; then
    echo "This installer is only for the inspected Retroid Pocket 6." >&2
    exit 1
fi

applications=${HOME}/Applications
custom_systems=${HOME}/ES-DE/custom_systems
desktop_entries=${HOME}/.local/share/applications

esde_url=https://gitlab.com/es-de/emulationstation-de/-/package_files/357718204/download
armsx2_url=https://github.com/ARMSX2/ARMSX2/releases/download/nightly-20261011/ARMSX2-nightly-20261011-0076b5c389-Linux-arm64-4K-pages.AppImage
armsx2_sha256=850124004329088c32df6e59c5f44133df7e1d6aeeb95cd08e792a756d12a799
armada_commit=f1e136a24ceff4ba1817dfb71613842e764558ee
template_base=https://raw.githubusercontent.com/armada-os/armada/${armada_commit}/decky/armada-store/templates/es-de

install -d -m 0755 "${applications}" "${custom_systems}" "${desktop_entries}" "${HOME}/ROMs/ps2"

download_appimage() {
    local url=$1
    local destination=$2
    local expected_sha=${3:-}
    local temporary
    temporary=$(mktemp "${applications}/.download.XXXXXX")
    trap 'rm -f -- "${temporary}"' RETURN
    curl --proto '=https' --tlsv1.2 --location --fail --show-error --retry 3 \
        --output "${temporary}" "${url}"
    if [[ -n ${expected_sha} ]]; then
        echo "${expected_sha}  ${temporary}" | sha256sum --check --status
    fi
    chmod 0755 "${temporary}"
    mv -f -- "${temporary}" "${destination}"
    trap - RETURN
}

echo "Installing ES-DE 3.5.0 ARM64..."
download_appimage "${esde_url}" "${applications}/ES-DE.AppImage"

echo "Installing ARMSX2 nightly-20261011 ARM64 (4K pages)..."
download_appimage "${armsx2_url}" "${applications}/ARMSX2.AppImage" "${armsx2_sha256}"

echo "Installing Armada's pinned ES-DE mappings..."
for file in es_find_rules.xml es_systems.xml; do
    temporary=$(mktemp "${custom_systems}/.${file}.XXXXXX")
    curl --proto '=https' --tlsv1.2 --location --fail --show-error --retry 3 \
        --output "${temporary}" "${template_base}/${file}"
    chmod 0644 "${temporary}"
    mv -f -- "${temporary}" "${custom_systems}/${file}"
done

install -m 0644 /dev/stdin "${desktop_entries}/armada-es-de.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=ES-DE
Comment=Emulation frontend for ROM collections
Exec=${applications}/ES-DE.AppImage
Terminal=false
Categories=Game;Emulator;
X-Armada-Store=es-de
EOF

install -m 0644 /dev/stdin "${desktop_entries}/armada-armsx2.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=ARMSX2
Comment=PlayStation 2 emulator for ARM64
Exec=env QT_QPA_PLATFORM=wayland ${applications}/ARMSX2.AppImage
Terminal=false
Categories=Game;Emulator;
X-Armada-Store=armsx2
EOF

update-desktop-database "${desktop_entries}" 2>/dev/null || true

echo "Installed files and checksums:"
sha256sum "${applications}/ES-DE.AppImage" "${applications}/ARMSX2.AppImage"
file "${applications}/ES-DE.AppImage" "${applications}/ARMSX2.AppImage"
