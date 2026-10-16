#!/usr/bin/bash
# Graphical front end for enabling the runtime-only RP6 USB NCM link.

set -u

helper=${HOME}/retroid-pocket-tools/rp6-usb-transfer.sh
title='RP6 USB cable transfer'

if [[ ! -x ${helper} ]]; then
    kdialog --title "${title}" --error \
        "The USB transfer helper is missing."
    exit 1
fi

current_status=$(bash "${helper}" status 2>&1)
action=enable
verb=enabled
if grep -q '^gadget=present$' <<<"${current_status}"; then
    action=restart
    verb=restarted
fi

output=$(pkexec "${helper}" "${action}" 2>&1)
status=$?
if [[ ${status} -eq 0 ]]; then
    kdialog --title "${title}" --msgbox \
        "USB cable transfer was ${verb}."$'\n\n'"${output}"$'\n\n'"The cable link is ready. Tell Codex: ready"
    exit 0
fi

if [[ ${status} -eq 126 || ${status} -eq 127 ]]; then
    kdialog --title "${title}" --sorry \
        "Administrator authorization was cancelled. USB transfer was not changed."
else
    kdialog --title "${title}" --error \
        "USB transfer failed (exit ${status})."$'\n\n'"${output}"
fi
exit "${status}"
