#!/usr/bin/bash
# Configure the user-scoped ARMSX2 installation for the Pocket 6/ES-DE trial.

set -euo pipefail

if [[ $(uname -m) != aarch64 ]]; then
    echo "This configurator is only for the inspected ARM64 Armada system." >&2
    exit 1
fi
if ! tr -d '\0' </proc/device-tree/model | grep -Fq 'Retroid Pocket 6'; then
    echo "This configurator is only for the inspected Retroid Pocket 6." >&2
    exit 1
fi

app=${HOME}/Applications/ARMSX2.AppImage
data_dir=${HOME}/.config/ARMSX2
ini=${data_dir}/inis/PCSX2.ini
bios=${data_dir}/bios/ps2-bios.bin
wrapper=${HOME}/.local/bin/armsx2

if [[ ! -x ${app} ]]; then
    echo "ARMSX2 AppImage is not installed at ${app}." >&2
    exit 1
fi
if [[ ! -f ${ini} ]]; then
    echo "ARMSX2 configuration is missing; run the AppImage with -testconfig first." >&2
    exit 1
fi
if [[ ! -f ${bios} ]] || [[ $(stat -c %s "${bios}") -ne 4194304 ]]; then
    echo "A validated 4 MiB owner-provided PS2 BIOS is required at ${bios}." >&2
    exit 1
fi

set_ini_value() {
    local section=$1
    local key=$2
    local value=$3
    local temporary
    temporary=$(mktemp --tmpdir "PCSX2.ini.XXXXXX")
    trap 'rm -f -- "${temporary}"' RETURN

    awk -v section="${section}" -v key="${key}" -v value="${value}" '
        BEGIN { in_section = 0; found_section = 0; wrote_key = 0 }
        /^\[/ {
            if (in_section && !wrote_key) {
                print key " = " value
                wrote_key = 1
            }
            in_section = ($0 == "[" section "]")
            if (in_section)
                found_section = 1
        }
        in_section && $0 ~ "^[[:space:]]*" key "[[:space:]]*=" {
            if (!wrote_key)
                print key " = " value
            wrote_key = 1
            next
        }
        { print }
        END {
            if (!found_section) {
                print ""
                print "[" section "]"
                print key " = " value
            }
            else if (in_section && !wrote_key) {
                print key " = " value
            }
        }
    ' "${ini}" >"${temporary}"
    install -m 0600 "${temporary}" "${ini}"
    trap - RETURN
    rm -f -- "${temporary}"
}

ini_backup=${ini}.before-rp6-controller-trial
if [[ ! -e ${ini_backup} ]]; then
    install -m 0600 "${ini}" "${ini_backup}"
fi

set_ini_value UI SetupWizardIncomplete false
set_ini_value UI StartFullscreen true
set_ini_value UI DoubleClickTogglesFullscreen false
set_ini_value UI HideMainWindowWhenRunning true
set_ini_value UI ConfirmShutdown false
set_ini_value Filenames BIOS ps2-bios.bin
set_ini_value EmuCore EnableFastBoot true
set_ini_value InputSources SDL true
set_ini_value InputSources SDLControllerEnhancedMode true

# InputPlumber exposes the integrated controls as SDL controller 0 using Xbox
# positional names. On the Pocket 6, the printed X button is the north/Y
# position, so Select+X maps to Back+Y.
set_ini_value Hotkeys OpenPauseMenu 'SDL-0/Back & SDL-0/Y'
set_ini_value Hotkeys ShutdownVM 'SDL-0/Back & SDL-0/Start'
set_ini_value Hotkeys SaveStateToSlot 'SDL-0/Back & SDL-0/RightShoulder'
set_ini_value Hotkeys LoadStateFromSlot 'SDL-0/Back & SDL-0/LeftShoulder'

set_ini_value Pad1 Type DualShock2
set_ini_value Pad1 Up SDL-0/DPadUp
set_ini_value Pad1 Right SDL-0/DPadRight
set_ini_value Pad1 Down SDL-0/DPadDown
set_ini_value Pad1 Left SDL-0/DPadLeft
set_ini_value Pad1 Triangle SDL-0/Y
set_ini_value Pad1 Circle SDL-0/B
set_ini_value Pad1 Cross SDL-0/A
set_ini_value Pad1 Square SDL-0/X
set_ini_value Pad1 Select SDL-0/Back
set_ini_value Pad1 Start SDL-0/Start
set_ini_value Pad1 L1 SDL-0/LeftShoulder
set_ini_value Pad1 L2 SDL-0/+LeftTrigger
set_ini_value Pad1 R1 SDL-0/RightShoulder
set_ini_value Pad1 R2 SDL-0/+RightTrigger
set_ini_value Pad1 L3 SDL-0/LeftStick
set_ini_value Pad1 R3 SDL-0/RightStick
set_ini_value Pad1 LUp SDL-0/-LeftY
set_ini_value Pad1 LRight SDL-0/+LeftX
set_ini_value Pad1 LDown SDL-0/+LeftY
set_ini_value Pad1 LLeft SDL-0/-LeftX
set_ini_value Pad1 RUp SDL-0/-RightY
set_ini_value Pad1 RRight SDL-0/+RightX
set_ini_value Pad1 RDown SDL-0/+RightY
set_ini_value Pad1 RLeft SDL-0/-RightX
set_ini_value Pad1 LargeMotor SDL-0/LargeMotor
set_ini_value Pad1 SmallMotor SDL-0/SmallMotor

install -d -m 0755 "$(dirname "${wrapper}")"
if [[ -e ${wrapper} && ! -e ${wrapper}.before-rp6-frontend-trial ]]; then
    install -m 0755 "${wrapper}" "${wrapper}.before-rp6-frontend-trial"
fi
install -m 0755 /dev/stdin "${wrapper}" <<'EOF'
#!/usr/bin/bash
exec "${HOME}/Applications/ARMSX2.AppImage" -batch -fullscreen "$@"
EOF

printf 'Configured ARMSX2 with BIOS ROM version: '
LC_ALL=C grep -aoE '0[0-9]{3}[A-Z]{2}[0-9]{8}' "${bios}" | head -n 1
printf 'Controller hotkeys: Select+X opens the pause menu; Select+Start exits; Select+R1 saves and Select+L1 loads the current state slot.\n'

