#!/usr/bin/bash
# Prepare and inspect the isolated RPCS3/Terraria trial on the Pocket 6.

set -euo pipefail

app=${HOME}/Applications/RPCS3.AppImage
portable_home=${app}.home
firmware=${HOME}/retroid-pocket-tools/rpcs3-trial/PS3UPDAT.PUP
game=${HOME}/ROMs/ps3/Terraria.iso
input_profile=${portable_home}/.config/rpcs3/input_configs/global/RP6.yml

app_sha256=00ef583c744e74b0b53e63a86d1893b014a33d23bb3c7c5af8e15c3cdf90c92c
firmware_sha256=158471fd834f8ea8036136b6aab43cd86c7ba73d79ca30e0af3c0fe0001cf365
game_sha256=0b360c76e908a37904e3a6e82b87b55fb62bb92eca982369e6edd0ecb3562c9b

usage() {
    echo "Usage: $0 {status|install-firmware|configure-controller|launch}" >&2
    exit 2
}

assert_device() {
    if [[ $(uname -m) != aarch64 ]]; then
        echo "This trial is only for the inspected ARM64 Armada system." >&2
        exit 1
    fi
    if ! tr -d '\0' </proc/device-tree/model | grep -Fq 'Retroid Pocket 6'; then
        echo "This trial is only for the inspected Retroid Pocket 6." >&2
        exit 1
    fi
}

check_file() {
    local path=$1
    local expected=$2

    if [[ ! -f ${path} ]]; then
        echo "Missing required file: ${path}" >&2
        exit 1
    fi
    echo "${expected}  ${path}" | sha256sum --check --status || {
        echo "Checksum mismatch: ${path}" >&2
        exit 1
    }
}

firmware_version() {
    local version_file=${portable_home}/.config/rpcs3/dev_flash/vsh/etc/version.txt
    if [[ -f ${version_file} ]]; then
        sed -n 's/^release:\([^:]*\):.*/\1/p' "${version_file}" | head -n 1
    fi
}

status() {
    check_file "${app}" "${app_sha256}"
    check_file "${firmware}" "${firmware_sha256}"
    check_file "${game}" "${game_sha256}"

    local installed_version
    installed_version=$(firmware_version)
    printf 'RPCS3 AppImage: verified\n'
    printf 'Terraria BLUS31537 image: verified\n'
    if [[ -n ${installed_version} ]]; then
        printf 'PS3 firmware: installed (%s)\n' "${installed_version}"
    else
        printf 'PS3 firmware: not installed\n'
    fi
    if [[ -f ${input_profile} ]]; then
        printf 'RP6 controller profile: installed\n'
    else
        printf 'RP6 controller profile: not installed\n'
    fi
}

install_firmware() {
    check_file "${app}" "${app_sha256}"
    check_file "${firmware}" "${firmware_sha256}"
    install -d -m 0700 "${portable_home}"
    QT_QPA_PLATFORM=offscreen "${app}" --headless --installfw "${firmware}"

    local installed_version
    installed_version=$(firmware_version)
    if [[ -z ${installed_version} ]]; then
        echo "RPCS3 returned without installing firmware." >&2
        exit 1
    fi
    printf 'Installed PS3 firmware %s into the isolated portable home.\n' \
        "${installed_version}"
}

configure_controller() {
    local profile_dir temporary
    profile_dir=$(dirname "${input_profile}")
    install -d -m 0700 "${profile_dir}"
    temporary=$(mktemp "${profile_dir}/.RP6.yml.XXXXXX")
    trap 'rm -f -- "${temporary}"' RETURN

    install -m 0600 /dev/stdin "${temporary}" <<'EOF'
Player 1 Input:
  Handler: SDL
  Device: "Xbox Series X Controller 1"
  Config:
    Left Stick Left: LS X-
    Left Stick Down: LS Y-
    Left Stick Right: LS X+
    Left Stick Up: LS Y+
    Right Stick Left: RS X-
    Right Stick Down: RS Y-
    Right Stick Right: RS X+
    Right Stick Up: RS Y+
    Start: Start
    Select: Back
    PS Button: "Back&Start,Guide"
    Square: West
    Cross: South
    Circle: East
    Triangle: North
    Left: Left
    Down: Down
    Right: Right
    Up: Up
    R1: RB
    R2: RT
    R3: RS
    L1: LB
    L2: LT
    L3: LS
    Pressure Intensity Button: ""
    Pressure Intensity Percent: 50
    Left Stick Multiplier: 100
    Right Stick Multiplier: 100
    Left Stick Deadzone: 7849
    Right Stick Deadzone: 8689
    Left Trigger Threshold: 30
    Right Trigger Threshold: 30
    Left Pad Squircling Factor: 8000
    Right Pad Squircling Factor: 8000
    Color Value R: 0
    Color Value G: 0
    Color Value B: 20
    Blink LED when battery is below 20%: true
    Use LED as a battery indicator: false
    LED battery indicator brightness: 50
    Enable Large Vibration Motor: true
    Enable Small Vibration Motor: true
    Switch Vibration Motors: false
    Mouse Deadzone X Axis: 60
    Mouse Deadzone Y Axis: 60
    Mouse Acceleration X Axis: 200
    Mouse Acceleration Y Axis: 250
    Left Stick Lerp Factor: 100
    Right Stick Lerp Factor: 100
    Analog Button Lerp Factor: 100
    Trigger Lerp Factor: 100
    Device Class Type: 0
    Vendor ID: 1118
    Product ID: 2834
Player 2 Input:
  Handler: "Null"
  Device: "Null"
Player 3 Input:
  Handler: "Null"
  Device: "Null"
Player 4 Input:
  Handler: "Null"
  Device: "Null"
Player 5 Input:
  Handler: "Null"
  Device: "Null"
Player 6 Input:
  Handler: "Null"
  Device: "Null"
Player 7 Input:
  Handler: "Null"
  Device: "Null"
EOF

    if [[ -e ${input_profile} && ! -e ${input_profile}.before-rp6-trial ]]; then
        install -m 0600 "${input_profile}" "${input_profile}.before-rp6-trial"
    fi
    mv -f -- "${temporary}" "${input_profile}"
    trap - RETURN
    printf 'Configured the virtual Xbox controller as RPCS3 player 1.\n'
}

launch() {
    status
    if [[ -z $(firmware_version) ]]; then
        echo "Install firmware before launching Terraria." >&2
        exit 1
    fi

    export QT_QPA_PLATFORM=wayland
    export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
    export WAYLAND_DISPLAY=${WAYLAND_DISPLAY:-wayland-0}
    exec "${app}" --no-gui --fullscreen --input-config RP6 "${game}"
}

assert_device
case ${1:-} in
    status)
        status
        ;;
    install-firmware)
        install_firmware
        ;;
    configure-controller)
        configure_controller
        ;;
    launch)
        launch
        ;;
    *)
        usage
        ;;
esac
