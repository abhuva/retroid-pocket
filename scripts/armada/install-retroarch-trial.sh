#!/usr/bin/bash
# Install and configure the user-scoped ARM64 RetroArch Flatpak for ES-DE.

set -euo pipefail

ref=org.libretro.RetroArch
flatpak_ref=https://dl.flathub.org/repo/appstream/org.libretro.RetroArch.flatpakref
cores_url=https://buildbot.libretro.com/nightly/linux/aarch64/latest/
system_files_url=https://buildbot.libretro.com/assets/system/
gambatte_sha256=d057daf9c37ac208eca865b8a9172c6808aa5d5ca749071318945681ca0e5e1e
mesen_sha256=6420080d84c00bc43c1122deb9241fa3c4412bcaaeeb0d8b8067881e8f46990d
snes9x_sha256=c8ce1ec5d5c15f238e4cc0e4bf154b6e2937b8b8fd1f498c4376cd81929630c6
genesis_plus_gx_sha256=8ad707aa0ca623f1864a687cf578091dac38a5c0d1ab59ef37893516e1000221
mgba_sha256=b69b752ded6abc1f314fb8a88ccad9c1a7e721a1d65bb704418c38de03a24f52
parallel_n64_sha256=f264bc74b849f36be9f9a03ab42c2dd29477feb59021e5598a68fb176f13674b
beetle_psx_sha256=e32de6cee941b0e1dfdfe75ff3206bf5f487be4ca6eb90415087260bc5481a1f
ppsspp_sha256=ccf7a830d094809266aa934561c307b9bf85d3c38e4d0aa4457056a8ff5cabc2
ppsspp_assets_sha256=38989dc32a83afcb962c47de29c962477c4835169bb31989041d336e94de2177

temporary_files=()
temporary_dirs=()
cleanup() {
    if ((${#temporary_files[@]})); then
        rm -f -- "${temporary_files[@]}"
    fi
    if ((${#temporary_dirs[@]})); then
        rm -rf -- "${temporary_dirs[@]}"
    fi
}

install_verified_ppsspp_assets() {
    local expected_sha256=$1
    local system_dir=${config_dir}/system
    local assets_dir=${system_dir}/PPSSPP
    local marker=${assets_dir}/.rp6-assets-archive-sha256
    local assets_backup=${assets_dir}.before-rp6-frontend-trial
    local archive
    local staging

    if [[ -f ${marker} ]] && [[ $(<"${marker}") == "${expected_sha256}" ]] &&
        [[ -f ${assets_dir}/ppge_atlas.zim ]] &&
        printf '%s  %s\n' '866855cc330b9b95cc69135fb7b41d38' \
            "${assets_dir}/ppge_atlas.zim" | md5sum --check --status; then
        return
    fi

    archive=$(mktemp --tmpdir 'PPSSPP-assets.XXXXXX.zip')
    staging=$(mktemp -d --tmpdir 'PPSSPP-assets.XXXXXX')
    temporary_files+=("${archive}")
    temporary_dirs+=("${staging}")

    curl --proto '=https' --tlsv1.2 --fail --location \
        --silent --show-error "${system_files_url}PPSSPP.zip" --output "${archive}"
    printf '%s  %s\n' "${expected_sha256}" "${archive}" | sha256sum --check
    unzip -t "${archive}" >/dev/null
    if unzip -Z1 "${archive}" | grep -Eq '(^/|(^|/)\.\.(/|$))'; then
        printf 'Refusing unsafe PPSSPP asset archive paths.\n' >&2
        return 1
    fi
    if unzip -Z1 "${archive}" | grep -Ev '^PPSSPP(/|$)' | grep -q .; then
        printf 'Unexpected file outside the PPSSPP asset directory.\n' >&2
        return 1
    fi
    unzip -q "${archive}" -d "${staging}"
    [[ -d ${staging}/PPSSPP/lang ]]
    [[ -d ${staging}/PPSSPP/flash0 ]]
    printf '%s  %s\n' '866855cc330b9b95cc69135fb7b41d38' \
        "${staging}/PPSSPP/ppge_atlas.zim" | md5sum --check
    printf '%s\n' "${expected_sha256}" \
        >"${staging}/PPSSPP/.rp6-assets-archive-sha256"

    install -d -m 0755 "${system_dir}"
    if [[ -e ${assets_dir} ]]; then
        if [[ -e ${assets_backup} ]]; then
            printf 'PPSSPP assets differ and backup already exists: %s\n' \
                "${assets_backup}" >&2
            return 1
        fi
        mv -- "${assets_dir}" "${assets_backup}"
    fi
    mv -- "${staging}/PPSSPP" "${assets_dir}"
}
trap cleanup EXIT

set_string_option() {
    local key=$1
    local value=$2

    set_string_option_in_file "${config_file}" "${key}" "${value}"
}

set_string_option_in_file() {
    local target_file=$1
    local key=$2
    local value=$3

    touch "${target_file}"
    if grep -Eq "^${key}[[:space:]]*=" "${target_file}"; then
        sed -i "s|^${key}[[:space:]]*=.*|${key} = \"${value}\"|" "${target_file}"
    else
        printf '%s = "%s"\n' "${key}" "${value}" >>"${target_file}"
    fi
}

install_verified_core() {
    local core_name=$1
    local expected_sha256=$2
    local core_dir=${config_dir}/cores
    local core_file=${core_dir}/${core_name}
    local core_url=${cores_url}${core_name}.zip
    local archive
    local extracted
    local core_backup

    if [[ -f ${core_file} ]] && printf '%s  %s\n' "${expected_sha256}" "${core_file}" | sha256sum --check --status; then
        return
    fi

    archive=$(mktemp --tmpdir "${core_name}.XXXXXX.zip")
    extracted=$(mktemp --tmpdir "${core_name}.XXXXXX.so")
    temporary_files+=("${archive}" "${extracted}")

    curl --proto '=https' --tlsv1.2 --fail --location \
        --silent --show-error "${core_url}" --output "${archive}"
    [[ $(unzip -Z1 "${archive}") == "${core_name}" ]]
    unzip -p "${archive}" "${core_name}" >"${extracted}"
    printf '%s  %s\n' "${expected_sha256}" "${extracted}" | sha256sum --check
    file "${extracted}" | grep -F 'ELF 64-bit LSB shared object, ARM aarch64'

    install -d -m 0755 "${core_dir}"
    core_backup=${core_file}.before-rp6-frontend-trial
    if [[ -f ${core_file} && ! -e ${core_backup} ]]; then
        install -m 0755 "${core_file}" "${core_backup}"
    fi
    install -m 0755 "${extracted}" "${core_file}"
}

if ! flatpak info --user "${ref}" >/dev/null 2>&1; then
    flatpak install --user -y "${flatpak_ref}"
fi

flatpak override --user "${ref}" \
    --filesystem=/var/home/armada \
    --filesystem=/run/media

location=$(flatpak info --user --show-location "${ref}")
config_dir=${HOME}/.var/app/${ref}/config/retroarch
config_file=${config_dir}/retroarch.cfg
install -d -m 0755 "${config_dir}"

if [[ ! -f ${config_file} ]]; then
    install -m 0644 "${location}/files/etc/retroarch.cfg" "${config_file}"
    printf '\nconfig_save_on_exit = "true"\n' >>"${config_file}"
fi

if ! grep -Eq '^core_updater_buildbot_cores_url[[:space:]]*=[[:space:]]*"[^\"]+' "${config_file}"; then
    printf 'core_updater_buildbot_cores_url = "%s"\n' "${cores_url}" >>"${config_file}"
fi

# Keep one pre-trial configuration for a simple rollback. Do not replace it on
# later runs after RetroArch has accumulated user settings.
config_backup=${config_file}.before-rp6-frontend-trial
if [[ ! -e ${config_backup} ]]; then
    install -m 0600 "${config_file}" "${config_backup}"
fi

# InputPlumber exposes the integrated controls as one virtual Xbox Elite pad to
# RetroArch's udev backend. RetroArch calls that pad index 0 even though Linux
# also has a physical js0 node. Button 3 is the virtual Xbox north button, which
# is the Pocket 6's printed X button in its XABY layout.
set_string_option input_joypad_driver udev
set_string_option input_player1_joypad_index 0
set_string_option input_enable_hotkey_btn 6
set_string_option input_menu_toggle_btn 3
set_string_option input_exit_emulator_btn 7
set_string_option input_player1_analog_dpad_mode 1
set_string_option quit_press_twice false
set_string_option video_fullscreen true
set_string_option video_windowed_fullscreen true

# ES-DE's default Game Boy/Game Boy Color, NES, SNES, Mega Drive, GBA, N64,
# PlayStation, and PSP commands expect these cores. The "latest" URLs are intentionally
# fail-closed with the observed binary digests; revalidate and update a digest
# before accepting a newer nightly.
core_dir=${config_dir}/cores
install_verified_core gambatte_libretro.so "${gambatte_sha256}"
install_verified_core mesen_libretro.so "${mesen_sha256}"
install_verified_core snes9x_libretro.so "${snes9x_sha256}"
install_verified_core genesis_plus_gx_libretro.so "${genesis_plus_gx_sha256}"
install_verified_core mgba_libretro.so "${mgba_sha256}"
install_verified_core parallel_n64_libretro.so "${parallel_n64_sha256}"
install_verified_core mednafen_psx_libretro.so "${beetle_psx_sha256}"
install_verified_core ppsspp_libretro.so "${ppsspp_sha256}"
install_verified_ppsspp_assets "${ppsspp_assets_sha256}"

# PPSSPP's automatic backend followed the global OpenGL driver and produced a
# black screen on the Pocket 6's Wayland/Adreno desktop. Keep Vulkan scoped to
# PPSSPP so the already verified cores retain their current video path.
ppsspp_config_dir=${config_dir}/config/PPSSPP
ppsspp_options=${ppsspp_config_dir}/PPSSPP.opt
ppsspp_override=${ppsspp_config_dir}/PPSSPP.cfg
install -d -m 0755 "${ppsspp_config_dir}"
for ppsspp_file in "${ppsspp_options}" "${ppsspp_override}"; do
    if [[ -f ${ppsspp_file} && ! -e ${ppsspp_file}.before-rp6-vulkan-trial ]]; then
        install -m 0644 "${ppsspp_file}" "${ppsspp_file}.before-rp6-vulkan-trial"
    fi
done
set_string_option_in_file "${ppsspp_options}" ppsspp_backend vulkan
set_string_option_in_file "${ppsspp_override}" video_driver vulkan

flatpak run "${ref}" --version
printf 'Verified cores:\n'
sha256sum \
    "${core_dir}/gambatte_libretro.so" \
    "${core_dir}/mesen_libretro.so" \
    "${core_dir}/snes9x_libretro.so" \
    "${core_dir}/genesis_plus_gx_libretro.so" \
    "${core_dir}/mgba_libretro.so" \
    "${core_dir}/parallel_n64_libretro.so" \
    "${core_dir}/mednafen_psx_libretro.so" \
    "${core_dir}/ppsspp_libretro.so"
printf 'PPSSPP assets archive SHA-256: %s\n' "${ppsspp_assets_sha256}"
printf 'Controller hotkeys: Select+X opens the menu; Select+Start exits.\n'
