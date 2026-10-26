#!/usr/bin/bash
# Graphical front end for the root-only, read-only RP6 DAPM collector.

set -u

collector=${HOME}/retroid-pocket-tools/collect-rp6-dapm.sh
title='RP6 audio diagnostics'

if [[ ! -x ${collector} ]]; then
    kdialog --title "${title}" --error "The diagnostic collector is missing."
    exit 1
fi

output=$(pkexec "${collector}" 2>&1)
status=$?
if [[ ${status} -eq 0 ]]; then
    kdialog --title "${title}" --msgbox \
        "${output}"$'\n\nThe snapshot is ready. Tell Codex: ready'
    exit 0
fi

if [[ ${status} -eq 126 || ${status} -eq 127 ]]; then
    kdialog --title "${title}" --sorry \
        "Administrator authorization was cancelled. No diagnostics were collected."
else
    kdialog --title "${title}" --error \
        "The diagnostic collector failed (exit ${status})."$'\n\n'"${output}"
fi
exit "${status}"
