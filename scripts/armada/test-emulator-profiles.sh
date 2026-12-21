#!/usr/bin/env bash
# Offline integration test using the two private December archive directories.
# Run on the PC with Git Bash or on Linux. No emulator binaries are executed.
set -euo pipefail

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
archives=${1:-"$here/../../backups"}
previous="$archives/emu-update-20261221"
enhanced="$archives/emu-enhance-20261221"
if [[ ! -f $previous/PPSSPP.zip || ! -f $enhanced/bsnes_libretro.so.zip ]]; then
    echo "Supply the directory containing both private emulator checkpoints." >&2
    exit 2
fi

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export HOME="$work/test home"
export TMPDIR="$work/tmp"
mkdir -p "$HOME" "$TMPDIR" "$work/flatpak/files/etc"
printf 'video_driver = "gl"\n' > "$work/flatpak/files/etc/retroarch.cfg"

# Run installers in subshells so these functions intercept every network and
# package-manager call. Refuse missing fixtures instead of using the network.
flatpak() {
    printf 'flatpak\n' >> "$work/calls"
    if [[ $* == *--show-location* ]]; then
        printf '%s\n' "$work/flatpak"
    fi
}
curl() {
    local dest= url= base
    while (( $# )); do
        case $1 in
            --output) dest=$2; shift ;;
            https://*) url=$1 ;;
        esac
        shift
    done
    base=${url##*/}
    if [[ $base == mednafen_psx*_libretro.so.zip ]]; then
        local core='Beetle PSX' prefix=beetle_psx
        if [[ $base == mednafen_psx_hw* ]]; then
            core='Beetle PSX HW'
            prefix=beetle_psx_hw
        fi
        grep -Fqx "${prefix}_skip_bios = \"enabled\"" "$opts/$core/$core.opt"
    fi
    case "$base" in
        es_systems.xml|es_find_rules.xml) echo '<seed/>' > "$dest" ;;
        *.zip)
            if [[ -f $enhanced/$base ]]; then
                cp "$enhanced/$base" "$dest"
            else
                cp "$previous/$base" "$dest"
            fi ;;
        *) echo "Unexpected download" >&2; return 1 ;;
    esac
}

run_retroarch() {
    (source "$here/install-retroarch-trial.sh") > "$work/retroarch.log"
}
expect_boot_guard() {
    # Keep errexit enabled in the installer. Bash suppresses it for sources
    # evaluated directly as an if-condition.
    : > "$work/calls"
    set +e
    run_retroarch 2> "$work/stopped.log"
    local status=$?
    set -e
    [[ $status != 0 && ! -s $work/calls ]]
    grep -Fq "$1" "$work/stopped.log"
}
run_frontend() {
    # Exercise the actual seed logic without device checks or app downloads.
    (applications="$HOME/Applications"
     custom_systems="$HOME/ES-DE/custom_systems"
     desktop_entries="$HOME/.local/share/applications"
     template_base=https://example.invalid
     mkdir -p "$custom_systems" "$desktop_entries"
     source "$work/seed.sh")
}
sed -n '/^# A configured handheld/,/^fi$/p' "$here/install-emulation-trial.sh" > "$work/seed.sh"
run_frontend
xml="$HOME/ES-DE/custom_systems/es_systems.xml"
rules="$HOME/ES-DE/custom_systems/es_find_rules.xml"
entry="$HOME/.local/share/applications/armada-es-de.desktop"
grep -Fxq '<seed/>' "$xml"
grep -Fxq '<seed/>' "$rules"
grep -Fq 'ES-DE.AppImage' "$entry"
printf 'custom systems\n' > "$xml"
printf 'custom rules\n' > "$rules"
printf 'custom launcher\n' > "$entry"
run_frontend
grep -Fxq 'custom systems' "$xml"
grep -Fxq 'custom rules' "$rules"
grep -Fxq 'custom launcher' "$entry"

root="$HOME/.var/app/org.libretro.RetroArch/config/retroarch"
opts="$root/config"
run_retroarch
psp="$opts/PPSSPP/PPSSPP.opt"
hw="$opts/Beetle PSX HW/Beetle PSX HW"
bsnes="$opts/bsnes/bsnes.opt"
cores=("$root"/cores/*_libretro.so)
[[ ${#cores[@]} == 11 ]]
grep -Fxq 'video_driver = "gl"' "$root/retroarch.cfg"
grep -Fxq 'ppsspp_internal_resolution = "1920x1088"' "$psp"
grep -Fxq 'video_driver = "vulkan"' "$hw.cfg"
grep -Fxq 'beetle_psx_hw_skip_bios = "enabled"' "$hw.opt"
grep -Fxq 'beetle_psx_hw_internal_resolution = "4x"' "$hw.opt"
grep -Fxq 'bsnes_mode7_scale = "4x"' "$bsnes"
sed -i 's/1920x1088/1440x816/' "$psp"
sed -i 's/4x/2x/' "$hw.opt" "$bsnes"
printf 'beetle_psx_hw_internal_resolution = "1x(native)"\n' > "$opts/Beetle PSX HW/sample.opt"
mkdir -p "$root/saves/Beetle PSX HW"
printf 'test marker\n' > "$root/saves/Beetle PSX HW/sample.srm"
sha256sum "$psp" "$hw.opt" "$bsnes" "$opts/Beetle PSX HW/sample.opt" \
    "$root/saves/Beetle PSX HW/sample.srm" "${cores[@]}" > "$work/check.sha256"
run_retroarch
sha256sum --check --quiet "$work/check.sha256"

# Neither a conflicting backup nor a failed final rename may mix versions.
core="$root/cores/ppsspp_libretro.so"
assets="$root/system/PPSSPP"
mv "$core" "$work/current-core"
mv "$assets" "$work/current-assets"
printf 'old core\n' > "$core"
mkdir -p "$assets" "$assets.before-rp6-frontend-trial"
printf 'old assets\n' > "$assets/old"
printf 'existing backup\n' > "$assets.before-rp6-frontend-trial/keep"
expect_pair_failure() {
    set +e
    run_retroarch 2> "$work/pair-error.log"
    local status=$?
    set -e
    [[ $status != 0 ]]
    grep -Fq "$1" "$work/pair-error.log"
    grep -Fxq 'old core' "$core"
    grep -Fxq 'old assets' "$assets/old"
}
expect_pair_failure 'backup already exists'
grep -Fxq 'existing backup' "$assets.before-rp6-frontend-trial/keep"
mv "$assets.before-rp6-frontend-trial" "$work/existing-backup"
mv() {
    if [[ ${!#} == "$core" ]]; then
        echo 'simulated core rename failure' >&2
        return 1
    fi
    command mv "$@"
}
expect_pair_failure 'simulated core rename failure'
unset -f mv
run_retroarch
cmp "$work/current-core" "$core"
cmp "$work/current-assets/ppge_atlas.zim" "$assets/ppge_atlas.zim"
grep -Fxq 'old assets' "$assets.before-rp6-frontend-trial/old"

# A disabled or missing Skip BIOS must stop an OpenBIOS upgrade before
# Flatpak or a core is touched. An unrelated .bin is not PS1 firmware.
soft="$opts/Beetle PSX/Beetle PSX.opt"
printf 'unrelated\n' > "$root/system/other.bin"
printf 'beetle_psx_skip_bios = "disabled"\n' > "$soft"
expect_boot_guard 'beetle_psx_skip_bios'
grep -Fqx 'beetle_psx_skip_bios = "disabled"' "$soft"
printf 'unrelated = "true"\n' > "$soft"
expect_boot_guard 'beetle_psx_skip_bios'
printf 'fixture\n' > "$root/system/SCPH5501.BIN"
run_retroarch
grep -Fqx 'unrelated = "true"' "$soft"
mv "$root/system/SCPH5501.BIN" "$work/fixture"

# With no local .opt, the active options may live in the global fallback.
mv "$soft" "$work/software.opt"
mv "$hw.opt" "$work/hardware.opt"
mv "$bsnes" "$work/bsnes.opt"
mv "$psp" "$work/ppsspp.opt"
fallback="$root/retroarch-core-options.cfg"
cat > "$fallback" <<'EOF'
beetle_psx_hw_skip_bios = "disabled"
beetle_psx_hw_internal_resolution = "2x"
bsnes_mode7_scale = "3x"
ppsspp_internal_resolution = "1440x816"
EOF
expect_boot_guard 'beetle_psx_hw_skip_bios'
sed -i 's/"disabled"/"enabled"/' "$fallback"
cp "$fallback" "$work/expected"
run_retroarch
cmp "$work/expected" "$fallback"
[[ ! -e $hw.opt && ! -e $bsnes && ! -e $psp ]]
grep -Fqx 'beetle_psx_skip_bios = "enabled"' "$soft"
mv "$fallback" "$HOME/shared options.cfg"
printf 'core_options_path = "~/shared options.cfg"\n' >> "$root/retroarch.cfg"
run_retroarch
cmp "$work/expected" "$HOME/shared options.cfg"
[[ ! -e $hw.opt && ! -e $bsnes && ! -e $psp ]]

# With global-only options, an enabled local key cannot fix a disabled
# global setting. Both sources must stay unchanged on rejection.
printf 'global_core_options = "true"\n' >> "$root/retroarch.cfg"
printf 'beetle_psx_skip_bios = "disabled"\n' >> "$HOME/shared options.cfg"
expect_boot_guard 'beetle_psx_skip_bios'
grep -Fq 'shared options.cfg' "$work/stopped.log"
grep -Fqx 'beetle_psx_skip_bios = "disabled"' "$HOME/shared options.cfg"
grep -Fqx 'beetle_psx_skip_bios = "enabled"' "$soft"
sed -i 's/global_core_options = "true"/global_core_options = "1"/' "$root/retroarch.cfg"
expect_boot_guard 'beetle_psx_skip_bios'
grep -Fq 'shared options.cfg' "$work/stopped.log"
sed -i 's|~/shared options.cfg|relative.cfg|' "$root/retroarch.cfg"
expect_boot_guard 'core_options_path'
echo 'Emulator profile checks passed.'
