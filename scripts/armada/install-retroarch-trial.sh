#!/usr/bin/bash
# Install and configure the user-scoped ARM64 RetroArch Flatpak for ES-DE.

set -euo pipefail

ref=org.libretro.RetroArch
flatpak_ref=https://dl.flathub.org/repo/appstream/org.libretro.RetroArch.flatpakref
cores_url=https://buildbot.libretro.com/nightly/linux/aarch64/latest/
system_files_url=https://buildbot.libretro.com/assets/system/
gambatte_sha256=d4589be1aac66bca7df63ff232d5ea89724c0c0277acccc29c681042a0764fa4
mesen_sha256=b55619f84807e8ee6734620318b56350fcb6be770bdf8a19d9d2d83a0773a6af
mesen2_sha256=6f7da7b9619b9bb5ba722f00fd8a6654a11ebfa1cbbda52e1cc4fc9b340f5b6a
bsnes_sha256=331b177602a705e0def48c6d81ec2cbcbaea56019bc4c8c68af5fe0bebef89ad
beetle_hw_sha256=705f453524f8963b9c06d6213098aacfb74692fad8a78deff2c298bd56357f0c
snes9x_sha256=f043467c9fd5e5d797432169d7a802d74b495fb86563f84ef8c4574bbb36c2a5
genesis_plus_gx_sha256=5bf3795ec7a6d90028be2e90655a21472b165957acaaab9323d44804b690a339
mgba_sha256=62d3e8cce25975680fc8f819c98d40c15a9fb1d5b1617b65b7c22e18b992d6a3
parallel_n64_sha256=1c95f5fa4f3f1804abf8d295ff3f96380dae873192e3a88948f73a084ddab199
beetle_psx_sha256=fd0ef26f6422aebb5a40e3bbae45b90731b701c839888de3f90ed356d3cd3cb2
ppsspp_sha256=1a04243436269bbe5135e369078b08cec12644c6efb2d3690951d5a4ffb094c6
ppsspp_assets_sha256=d810b1020a2772787e764dedaccbb7d77ec71a03b4ed2cf733dbb3f0c8e88a15

temporary_files=()
temporary_dirs=()
pending_core=
pending_assets=
restore_assets=
cleanup() {
    # While the core is still staged, undo any interrupted assets swap.
    # Both staging paths are on the same filesystem as their targets.
    if [[ -n $pending_assets && ( -e $pending_assets || -e $pending_core ) ]]; then
        if [[ ! -e $pending_assets && -d $assets_dir ]]; then
            mv -T -- "$assets_dir" "$pending_assets" || return 1
        fi
        if [[ -n $restore_assets && -d $restore_assets && ! -e $assets_dir ]]; then
            mv -T -- "$restore_assets" "$assets_dir" || return 1
        fi
    fi
    if ((${#temporary_files[@]})); then
        rm -f -- "${temporary_files[@]}"
    fi
    if ((${#temporary_dirs[@]})); then
        rm -rf -- "${temporary_dirs[@]}"
    fi
}

prepare_ppsspp_assets() {
    local expected_sha256=$1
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
    temporary_files+=("${archive}")
    mkdir -p -- "$system_dir"
    staging=$(mktemp -d "$system_dir/.PPSSPP-assets.XXXXXX")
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

    if [[ -e ${assets_dir} ]]; then
        if [[ -e ${assets_backup} || -L ${assets_backup} ]]; then
            printf 'PPSSPP assets differ and backup already exists: %s\n' \
                "${assets_backup}" >&2
            return 1
        fi
        restore_assets=$assets_backup
    fi
    pending_assets=$staging/PPSSPP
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

prepare_verified_core() {
    pending_core=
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
    pending_core=$(mktemp "$core_dir/.$core_name.XXXXXX")
    temporary_files+=("$pending_core")
    install -m 0755 "$extracted" "$pending_core"
}

install_verified_core() {
    prepare_verified_core "$@"
    if [[ -n $pending_core ]]; then
        mv -fT -- "$pending_core" "$core_dir/$1"
    fi
}

install_ppsspp_pair() {
    # Validate both downloads and any backup conflict before publishing either.
    assets_dir=$system_dir/PPSSPP
    prepare_verified_core ppsspp_libretro.so "$ppsspp_sha256"
    prepare_ppsspp_assets "$ppsspp_assets_sha256"
    if [[ -n $restore_assets ]]; then
        mv -T -- "$assets_dir" "$restore_assets"
    fi
    if [[ -n $pending_assets ]]; then
        mv -T -- "$pending_assets" "$assets_dir"
    fi
    if [[ -n $pending_core ]]; then
        mv -fT -- "$pending_core" "$core_dir/ppsspp_libretro.so"
    fi
}

config_dir=${HOME}/.var/app/${ref}/config/retroarch
config_file=${config_dir}/retroarch.cfg

# Read the first active RetroArch assignment, quoted or unquoted. Never
# source settings as shell code.
read_setting() {
    [[ -f $1 ]] || return 0
    awk -v key="$2" '
        $0 ~ "^[[:space:]]*" key "[[:space:]]*=" {
            sub(/^[^=]*=[[:space:]]*/, "")
            if (sub(/^"/, "")) sub(/".*/, "")
            else sub(/[[:space:]#].*/, "")
            print
            exit
        }' "$1"
}

profile_path() {
    case $1 in
        ""|default) printf '%s\n' "$2" ;;
        "~/"*) printf '%s/%s\n' "$HOME" "${1:2}" ;;
        /*) printf '%s\n' "$1" ;;
        *)
            # Flatpak's launch directory can differ from this shell's cwd.
            printf 'Use an absolute or ~/ path for %s before installing.\n' "$3" >&2
            return 1 ;;
    esac
}

# RetroArch 1.22.2 inherits global options until a per-core file exists.
# Keep inherited options active until RetroArch writes the core's own file.
global_path=$(read_setting "$config_file" core_options_path)
global_options=$(profile_path "$global_path" "$config_dir/retroarch-core-options.cfg" core_options_path)
global_only=$(read_setting "$config_file" global_core_options)
options_dir=$(profile_path "$(read_setting "$config_file" rgui_config_directory)" "$config_dir/config" rgui_config_directory)
system_dir=$(profile_path "$(read_setting "$config_file" system_directory)" "$config_dir/system" system_directory)
beetle_options="$options_dir/Beetle PSX/Beetle PSX.opt"
hw_dir="$options_dir/Beetle PSX HW"
hw_opts="$hw_dir/Beetle PSX HW.opt"
bsnes_opts="$options_dir/bsnes/bsnes.opt"
ppsspp_config_dir="$options_dir/PPSSPP"
ppsspp_options="$ppsspp_config_dir/PPSSPP.opt"
ppsspp_override="$ppsspp_config_dir/PPSSPP.cfg"

inherits_options() {
    [[ $global_only == true || $global_only == 1 ]] && return 0
    [[ ! -e $1 && -f $global_options ]] || return 1
    # The software core's prefix also starts every HW key.
    awk -v prefix="$2" '
        prefix == "beetle_psx_" && /^[[:space:]]*beetle_psx_hw_/ { next }
        $0 ~ "^[[:space:]]*" prefix "[[:alnum:]_]+[[:space:]]*=" { found = 1 }
        END { exit !found }' "$global_options"
}

check_beetle_boot() {
    local options=$1 prefix=$2 key=${2}skip_bios
    if inherits_options "$options" "$prefix"; then
        options=$global_options
    elif [[ ! -e $options ]]; then
        return 0  # A new profile receives Skip BIOS below.
    fi
    if [[ $(read_setting "$options" "$key") != enabled ]]; then
        printf 'OpenBIOS can stall with this Beetle build. No cores changed.\n' >&2
        printf 'Back up %s and set %s = "enabled" before retrying.\n' "$options" "$key" >&2
        return 1
    fi
}

has_psx_firmware() {
    local file name
    for file in "$system_dir"/*.[bB][iI][nN]; do
        [[ -s $file ]] || continue
        name=${file##*/}
        case ${name,,} in
            scph550[0123].bin|scph5552.bin|scph7003.bin|psxonpsp660.bin|ps1_rom.bin) return 0 ;;
        esac
    done
    return 1
}

# Check the known built-in OpenBIOS case before any package or profile writes.
if ! has_psx_firmware; then
    check_beetle_boot "$beetle_options" beetle_psx_
    check_beetle_boot "$hw_opts" beetle_psx_hw_
fi

if ! flatpak info --user "${ref}" >/dev/null 2>&1; then
    flatpak install --user -y "${flatpak_ref}"
fi

flatpak override --user "${ref}" \
    --filesystem=/var/home/armada \
    --filesystem=/run/media

location=$(flatpak info --user --show-location "${ref}")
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

# The 2026-12-20 Beetle PSX build stalls during OpenBIOS startup on this RP6.
# Set the working default for new profiles. Preserve existing per-user choices.
if [[ ! -e $beetle_options ]] && ! inherits_options "$beetle_options" beetle_psx_; then
    install -d -m 0755 "$(dirname "${beetle_options}")"
    set_string_option_in_file "${beetle_options}" beetle_psx_skip_bios enabled
fi

# These defaults apply only to new profiles. Preserve per-game overrides and
# migrate existing cards separately before changing ES-DE's core selection.
install -d -m 0755 "$hw_dir" "$options_dir/bsnes"
if [[ ! -e $hw_opts ]] && ! inherits_options "$hw_opts" beetle_psx_hw_; then
    set_string_option_in_file "${hw_opts}" beetle_psx_hw_skip_bios enabled
    set_string_option_in_file "${hw_opts}" beetle_psx_hw_renderer hardware
    set_string_option_in_file "${hw_opts}" beetle_psx_hw_internal_resolution 4x
    set_string_option_in_file "${hw_opts}" beetle_psx_hw_pgxp_mode "memory only"
    set_string_option_in_file "${hw_opts}" beetle_psx_hw_pgxp_texture enabled
fi
if [[ ! -e "$hw_dir/Beetle PSX HW.cfg" ]]; then
    set_string_option_in_file "${hw_dir}/Beetle PSX HW.cfg" video_driver vulkan
fi
if [[ ! -e $bsnes_opts ]] && ! inherits_options "$bsnes_opts" bsnes_; then
    set_string_option_in_file "${bsnes_opts}" bsnes_ppu_fast ON
    set_string_option_in_file "${bsnes_opts}" bsnes_mode7_scale 4x
    set_string_option_in_file "${bsnes_opts}" bsnes_mode7_perspective ON
fi

# Keep PPSSPP's Vulkan selection local to its core.
install -d -m 0755 "${ppsspp_config_dir}"
for ppsspp_file in "${ppsspp_options}" "${ppsspp_override}"; do
    if [[ -f ${ppsspp_file} && ! -e ${ppsspp_file}.before-rp6-vulkan-trial ]]; then
        install -m 0644 "${ppsspp_file}" "${ppsspp_file}.before-rp6-vulkan-trial"
    fi
done
if ! inherits_options "$ppsspp_options" ppsspp_; then
    if [[ -z $(read_setting "$ppsspp_options" ppsspp_internal_resolution) ]]; then
        set_string_option_in_file "$ppsspp_options" ppsspp_internal_resolution 1920x1088
    fi
    set_string_option_in_file "$ppsspp_options" ppsspp_backend vulkan
fi
set_string_option_in_file "${ppsspp_override}" video_driver vulkan

# ES-DE's default Game Boy/Game Boy Color, NES, SNES, Mega Drive, GBA, N64,
# PlayStation, and PSP commands expect these cores. The "latest" URLs are intentionally
# fail-closed with the observed binary digests; revalidate and update a digest
# before accepting a newer nightly.
core_dir=${config_dir}/cores
install_verified_core gambatte_libretro.so "${gambatte_sha256}"
install_verified_core mesen_libretro.so "${mesen_sha256}"
install_verified_core mesen2_libretro.so "${mesen2_sha256}"
install_verified_core bsnes_libretro.so "${bsnes_sha256}"
install_verified_core mednafen_psx_hw_libretro.so "${beetle_hw_sha256}"
install_verified_core snes9x_libretro.so "${snes9x_sha256}"
install_verified_core genesis_plus_gx_libretro.so "${genesis_plus_gx_sha256}"
install_verified_core mgba_libretro.so "${mgba_sha256}"
install_verified_core parallel_n64_libretro.so "${parallel_n64_sha256}"
install_verified_core mednafen_psx_libretro.so "${beetle_psx_sha256}"
install_ppsspp_pair

flatpak run "${ref}" --version
printf 'Verified cores:\n'
sha256sum \
    "${core_dir}/gambatte_libretro.so" \
    "${core_dir}/mesen_libretro.so" \
    "${core_dir}/mesen2_libretro.so" \
    "${core_dir}/bsnes_libretro.so" \
    "${core_dir}/mednafen_psx_hw_libretro.so" \
    "${core_dir}/snes9x_libretro.so" \
    "${core_dir}/genesis_plus_gx_libretro.so" \
    "${core_dir}/mgba_libretro.so" \
    "${core_dir}/parallel_n64_libretro.so" \
    "${core_dir}/mednafen_psx_libretro.so" \
    "${core_dir}/ppsspp_libretro.so"
printf 'PPSSPP assets archive SHA-256: %s\n' "${ppsspp_assets_sha256}"
printf 'Controller hotkeys: Select+X opens the menu; Select+Start exits.\n'
