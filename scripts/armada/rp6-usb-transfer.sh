#!/usr/bin/bash
# Runtime-only USB NCM networking for direct Windows <-> Armada file transfer.

set -euo pipefail

gadget=/sys/kernel/config/usb_gadget/rp6-transfer
function_name=ncm.usb0
config_name=c.1
device_address=169.254.77.1/16

usage() {
    echo "Usage: $0 {status|enable|restart|disable}" >&2
    exit 2
}

get_interface() {
    if [[ -r ${gadget}/functions/${function_name}/ifname ]]; then
        cat "${gadget}/functions/${function_name}/ifname"
    elif ip link show usb0 >/dev/null 2>&1; then
        echo usb0
    fi
}

status() {
    local interface
    interface=$(get_interface || true)

    if [[ -d ${gadget} ]]; then
        printf 'gadget=present\n'
        printf 'udc=%s\n' "$(<"${gadget}/UDC")"
    else
        printf 'gadget=absent\n'
    fi
    if [[ -n ${interface} ]] && ip link show "${interface}" >/dev/null 2>&1; then
        printf 'interface=%s\n' "${interface}"
        ip -brief address show dev "${interface}"
    else
        printf 'interface=absent\n'
    fi
}

disable() {
    local interface
    interface=$(get_interface || true)

    if [[ -n ${interface} ]] && ip link show "${interface}" >/dev/null 2>&1; then
        if systemctl is-active --quiet firewalld; then
            firewall-cmd --quiet --zone=trusted --remove-interface="${interface}" || true
        fi
        ip address flush dev "${interface}" || true
        ip link set "${interface}" down || true
        nmcli device set "${interface}" managed yes >/dev/null 2>&1 || true
    fi

    if [[ ! -d ${gadget} ]]; then
        echo "USB transfer gadget is already disabled."
        return
    fi

    if [[ -w ${gadget}/UDC ]] && [[ -n $(<"${gadget}/UDC") ]]; then
        printf '\n' >"${gadget}/UDC"
    fi
    [[ ! -L ${gadget}/configs/${config_name}/${function_name} ]] ||
        unlink "${gadget}/configs/${config_name}/${function_name}"
    [[ ! -d ${gadget}/configs/${config_name}/strings/0x409 ]] ||
        rmdir "${gadget}/configs/${config_name}/strings/0x409"
    [[ ! -d ${gadget}/configs/${config_name} ]] ||
        rmdir "${gadget}/configs/${config_name}"
    [[ ! -d ${gadget}/functions/${function_name} ]] ||
        rmdir "${gadget}/functions/${function_name}"
    [[ ! -d ${gadget}/strings/0x409 ]] || rmdir "${gadget}/strings/0x409"
    rmdir "${gadget}"
    echo "USB transfer gadget disabled."
}

enable() {
    local interface=''
    local udc=''

    if [[ -d ${gadget} ]]; then
        echo "USB transfer gadget already exists; disable it before enabling again." >&2
        exit 1
    fi

    modprobe libcomposite
    if [[ ! -d /sys/kernel/config/usb_gadget ]]; then
        echo "USB gadget ConfigFS did not appear after loading libcomposite." >&2
        exit 1
    fi

    # Do not displace an unrelated gadget already bound to this device controller.
    for udc_file in /sys/kernel/config/usb_gadget/*/UDC; do
        [[ -e ${udc_file} ]] || continue
        if [[ -n $(<"${udc_file}") ]]; then
            echo "Another USB gadget is already active: ${udc_file}" >&2
            exit 1
        fi
    done

    trap 'result=$?; if ((result != 0)); then disable || true; fi; exit ${result}' EXIT

    mkdir "${gadget}"
    printf '0x1d6b' >"${gadget}/idVendor"
    printf '0x0104' >"${gadget}/idProduct"
    printf '0x0100' >"${gadget}/bcdDevice"
    printf '0x0200' >"${gadget}/bcdUSB"

    mkdir "${gadget}/strings/0x409"
    printf 'RP6USB001' >"${gadget}/strings/0x409/serialnumber"
    printf 'Retroid Pocket 6' >"${gadget}/strings/0x409/manufacturer"
    printf 'Armada USB Transfer' >"${gadget}/strings/0x409/product"

    mkdir "${gadget}/configs/${config_name}"
    mkdir "${gadget}/configs/${config_name}/strings/0x409"
    printf 'USB NCM file transfer' \
        >"${gadget}/configs/${config_name}/strings/0x409/configuration"
    printf '250' >"${gadget}/configs/${config_name}/MaxPower"

    mkdir "${gadget}/functions/${function_name}"
    printf '02:00:00:00:77:01' >"${gadget}/functions/${function_name}/dev_addr"
    printf '02:00:00:00:77:02' >"${gadget}/functions/${function_name}/host_addr"
    # ConfigFS resolves this link from the gadget root, as shown in the
    # kernel gadget documentation. Creating it from another cwd can fail.
    (
        cd "${gadget}"
        ln -s "functions/${function_name}" "configs/${config_name}/"
    )

    udc=$(find /sys/class/udc -mindepth 1 -maxdepth 1 -printf '%f\n' | head -n 1)
    if [[ -z ${udc} ]]; then
        echo "No USB device controller is available." >&2
        exit 1
    fi
    printf '%s' "${udc}" >"${gadget}/UDC"

    for _ in {1..50}; do
        interface=$(get_interface || true)
        [[ -n ${interface} ]] && ip link show "${interface}" >/dev/null 2>&1 && break
        sleep 0.1
    done
    if [[ -z ${interface} ]] || ! ip link show "${interface}" >/dev/null 2>&1; then
        echo "The NCM network interface did not appear." >&2
        exit 1
    fi

    nmcli device set "${interface}" managed no >/dev/null 2>&1 || true
    ip address flush dev "${interface}"
    ip address add "${device_address}" dev "${interface}"
    ip link set "${interface}" up
    if systemctl is-active --quiet firewalld; then
        firewall-cmd --quiet --zone=trusted --add-interface="${interface}"
    fi

    trap - EXIT
    echo "USB transfer gadget enabled on ${interface} at ${device_address}."
    echo "Connect from Windows with: ssh armada@169.254.77.1"
}

restart() {
    disable
    sleep 1
    enable
}

action=${1:-}
case ${action} in
    status)
        status
        ;;
    enable|restart|disable)
        if ((EUID != 0)); then
            echo "${action} requires root; use sudo or pkexec." >&2
            exit 1
        fi
        "${action}"
        ;;
    *)
        usage
        ;;
esac
