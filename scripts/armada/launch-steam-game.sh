#!/usr/bin/bash
# Keep ES-DE suspended from Steam launch request until the selected game exits.

set -uo pipefail

steam_command=/usr/bin/steam
steam_logs=${HOME}/.local/share/Steam/logs
gameprocess_log=${steam_logs}/gameprocess_log.txt
compat_log=${steam_logs}/compat_log.txt
runtime_dir=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
lock_file=${runtime_dir}/rp6-esde-steam-game.lock
start_timeout_seconds=1800
fullscreen_script=${HOME}/retroid-pocket-tools/force-steam-game-fullscreen.js
fullscreen_plugin=rp6SteamGameFullscreen
fullscreen_guard_loaded=false
steam_started_by_guard=false

fail() {
    echo "Steam launch guard: $*" >&2
    exit 2
}

[[ $# -eq 1 ]] || fail 'expected one Steam desktop launcher path'
launcher=$1
[[ -r ${launcher} ]] || fail "launcher is not readable: ${launcher}"
[[ -x ${steam_command} ]] || fail "Steam command is unavailable: ${steam_command}"
command_line=$(grep -m1 '^Exec=' -- "${launcher}" || true)

appid=
if [[ ${command_line} =~ steam://rungameid/([0-9]+) ]]; then
    appid=${BASH_REMATCH[1]}
elif [[ ${command_line} =~ -applaunch[[:space:]]+([0-9]+) ]]; then
    appid=${BASH_REMATCH[1]}
fi
[[ -n ${appid} ]] || fail "could not read a Steam app ID from ${launcher}"

mkdir -p -- "${runtime_dir}"
exec 9>"${lock_file}"
if ! flock -n 9; then
    echo 'Steam launch guard: another game launch is already active.' >&2
    command -v notify-send >/dev/null 2>&1 && \
        notify-send 'Game already launching' 'Wait for the current game to exit before starting another.'
    exit 75
fi

log_size() {
    if [[ -f $1 ]]; then
        stat -c %s -- "$1" 2>/dev/null || printf '0\n'
    else
        printf '0\n'
    fi
}

log_delta() {
    local path=$1
    local offset=$2
    local current
    current=$(log_size "${path}")
    if (( current < offset )); then
        offset=0
    fi
    tail -c +$((offset + 1)) -- "${path}" 2>/dev/null || true
}

disable_fullscreen_guard() {
    if [[ ${fullscreen_guard_loaded} == true ]]; then
        gdbus call --session --dest org.kde.KWin --object-path /Scripting \
            --method org.kde.kwin.Scripting.unloadScript \
            "${fullscreen_plugin}" >/dev/null 2>&1 || true
    fi
}

enable_fullscreen_guard() {
    [[ -r ${fullscreen_script} ]] || return 0
    command -v gdbus >/dev/null 2>&1 || return 0
    gdbus call --session --dest org.kde.KWin --object-path /Scripting \
        --method org.kde.kwin.Scripting.unloadScript \
        "${fullscreen_plugin}" >/dev/null 2>&1 || true
    if gdbus call --session --dest org.kde.KWin --object-path /Scripting \
            --method org.kde.kwin.Scripting.loadScript \
            "${fullscreen_script}" "${fullscreen_plugin}" >/dev/null 2>&1; then
        gdbus call --session --dest org.kde.KWin --object-path /Scripting \
            --method org.kde.kwin.Scripting.start >/dev/null 2>&1 || true
        fullscreen_guard_loaded=true
    fi
}

stop_guard_started_steam() {
    [[ ${steam_started_by_guard} == true ]] || return 0
    pgrep -x steam >/dev/null 2>&1 || return 0

    echo 'Steam launch guard: requesting a clean Steam shutdown.'
    "${steam_command}" -shutdown >/dev/null 2>&1 || true
    for _ in {1..30}; do
        pgrep -x steam >/dev/null 2>&1 || return 0
        sleep 1
    done
}

cleanup() {
    disable_fullscreen_guard
    stop_guard_started_steam
}

gameprocess_offset=$(log_size "${gameprocess_log}")
compat_offset=$(log_size "${compat_log}")

trap cleanup EXIT
enable_fullscreen_guard

if pgrep -x steam >/dev/null 2>&1; then
    echo "Steam launch guard: requesting app ${appid} from the running client."
    "${steam_command}" "steam://rungameid/${appid}" >/dev/null 2>&1 || true
else
    echo "Steam launch guard: starting Steam silently for app ${appid}."
    steam_started_by_guard=true
    nohup "${steam_command}" -silent \
        "steam://rungameid/${appid}" >/dev/null 2>&1 &

    steam_deadline=$((SECONDS + 120))
    while ! pgrep -x steam >/dev/null 2>&1; do
        if (( SECONDS >= steam_deadline )); then
            fail 'timed out waiting for the Steam client to start'
        fi
        sleep 1
    done
fi

deadline=$((SECONDS + start_timeout_seconds))
tracked=false
while (( SECONDS < deadline )); do
    game_delta=$(log_delta "${gameprocess_log}" "${gameprocess_offset}")
    compat_delta=$(log_delta "${compat_log}" "${compat_offset}")

    if grep -Fq "AppID ${appid} adding PID" <<<"${game_delta}"; then
        tracked=true
        break
    fi

    # Steam records an immediate zero-session release when launch preparation
    # is cancelled or fails before a game process exists.
    if grep -F "ReleaseSession: appID ${appid} " <<<"${compat_delta}" | \
            grep -Fq 'released, 0 left'; then
        echo "Steam launch guard: app ${appid} ended before a game process started."
        exit 0
    fi

    if ! pgrep -x steam >/dev/null 2>&1; then
        fail 'Steam exited while preparing the game'
    fi
    sleep 1
done

if [[ ${tracked} != true ]]; then
    fail "timed out waiting for Steam app ${appid} to start"
fi

echo "Steam launch guard: app ${appid} is running."
while :; do
    game_delta=$(log_delta "${gameprocess_log}" "${gameprocess_offset}")
    if grep -Fq "Remove ${appid} from running list" <<<"${game_delta}"; then
        echo "Steam launch guard: app ${appid} exited."
        exit 0
    fi
    if ! pgrep -x steam >/dev/null 2>&1; then
        echo "Steam launch guard: Steam exited; returning to ES-DE."
        exit 0
    fi
    sleep 1
done
