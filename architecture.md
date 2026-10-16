# Retroid Pocket 6 system context

Last reconciled: 2026-10-14 (Europe/Berlin)

This document gives agents technical context for future diagnosis and changes.
It is not an assertion that every upstream feature is present in the locally
installed build.

## System topology

```text
Retroid Pocket 6 (SM8550)
|
|-- Internal storage
|   `-- Stock Retroid Android
|       |-- RetroArch
|       `-- Emulator games and user data
|
`-- SD card
    `-- Armada
        |-- Fedora bootc-based OS
        |-- SteamOS-like game mode
        |-- KDE desktop mode
        |-- Steam
        `-- Epic and GOG integration

Management PC (Windows)
|-- Android Platform Tools / ADB
|-- OpenSSH client
`-- Native USB NCM host driver
```

The two device operating systems are alternative boot environments. A tool or
service observed in one must not be assumed available in the other.

## Facts, observations, and open questions

### User-reported facts

- Armada is installed on the SD card and the original Android remains on
  internal storage.
- Steam, Epic, and GOG have been connected in Armada.
- RetroArch and emulator games are used on Android.
- The Fedora/KDE desktop may later be used for work.
- Microphone access is the current blocker for that broader use.

### Observed from the management PC on 2026-10-14

- `adb` and the Windows OpenSSH client are installed.
- USB ADB was authorized and identifies a Moorechip Retroid Pocket 6 with
  Android device/platform name `kalama` and QTI SoC identifier `QCS8550`.
- Android 13 / API 33; build ID `TKQ1.231222.001`; vendor incremental build
  `eng.RP6.20260616.144355`; security patch level `2024-01-01`.
- Kernel `5.15.123-android13-8-gf93164c6c8cf-dirty`, built 2026-06-15.
- ARM64 primary ABI, about 12 GB RAM, 1080 x 1920 physical display, and 369 dpi.
- The roughly 128 GB internal model exposes a 101 GB emulated-user-data
  filesystem; 46 GB was used and 54 GB available during inspection.
- A roughly 256 GB microSD block device is present with three partitions
  (approximately 500 MB, 1 GB, and the remaining 237 GB). Android mounted the
  first partition as public storage. This layout is consistent with, but does
  not by itself prove the health of, the Armada installation.
- The device booted slot `_b`. The bootloader reports unlocked
  (`flash.locked=0`, `vbmeta.device_state=unlocked`) and Verified Boot reports
  `orange`.
- RetroArch package `com.retroarch.aarch64` was upgraded in place from
  `1.16.0_GIT` to the official Libretro `1.22.2_GIT` ARM64 APK. Its signing
  certificate matched the previously installed package, so Android accepted
  an in-place update and retained application data.
- The Android PS2 path uses the PCEE2 ARM64 libretro core with Vulkan. A test
  boot of GTA Vice City v3.00 (`SLUS-20552`) reached the opening cutscene.
- The SSH configuration has no entry identifiable as this Retroid.
- No SSH server package/process was identified in Android, and TCP ports 22,
  2222, and 8022 were closed at the device's current Wi-Fi address.

### Still to verify

- Whether Android is rooted. Bootloader unlock state alone does not establish
  root access.
- Effective Armada SSH password-authentication policy; key authentication is
  verified, but administrator access is required to inspect the full daemon
  configuration.
- Full Armada bootc update/rollback health. The beta deployment was identified,
  but `rpm-ostree status` hits a metadata assertion and `bootc status` requires
  administrator authentication.
- A real Pocket 6 microphone capture test after a reversible UCM/routing
  prototype is prepared and approved.
- Physical suspend/resume drain, external display, and full-power-cycle boot
  timing tests.

### Observed from Armada on 2026-10-14

- Key-based SSH access works for user `armada`; the previous remembered SSH
  route was the Linux installation, not Android.
- Fedora 44, Armada beta bootc deployment, kernel 7.2.3, KDE Plasma 6.7.5,
  Gamescope 3.16.28, FEX 2608, and Mesa 26.2.2 are installed.
- Armada occupies all three partitions of the approximately 256 GB SD card.
  Its Btrfs data volume had about 150 GB free. Android internal partitions were
  not mounted.
- The Adreno 740 uses the Mesa Turnip Vulkan driver. The internal 1080×1920
  display runs at 120 Hz in Gamescope, with touch and the integrated controller
  detected.
- System startup measured 30.921 seconds; Steam's splash was displaced around
  46.3 seconds after the kernel clock started. Firmware/bootloader time is not
  included.
- `armada-session-default.service` originally selected Steam Gaming Mode on
  every boot. `/etc/systemd/system/armada-session-default.service.d/
  90-retroid-pocket-policy.conf` now replaces its command with
  `session-control default-desktop`. The service is enabled and the current
  session is KDE/Wayland. One normal reboot was owner-verified on 2026-10-15;
  image-update persistence remains untested.
- The Armada user's KDE autostart directory links `armada-es-de.desktop` to the
  existing application launcher of the same name. This starts the currently
  selected ES-DE AppImage after desktop login without replacing KDE as the
  session. Exiting ES-DE therefore reveals the desktop, and switching the
  application launcher between the custom and official builds automatically
  changes the next autostart target. The first reboot test on 2026-10-15
  reached the custom launcher, but no local controls or shutdown menu responded.
  Armada's unsaved controller preference had defaulted to `deck-uhid`; that
  target exposed no SDL/evdev gamepad, and ES-DE logged only a keyboard. A
  graceful remote reboot recovered KDE, and autostart was disabled over SSH.
  Repeated KWin DRM atomic-commit warnings were initially suspected, but the
  same warnings recurred during a later owner-observed responsive session and
  were not the apparent cause. A controlled nonpersistent `xbox-series` test
  restored virtual `js1`; the owner verified ES-DE navigation and A/B plus a
  RetroArch game's controls, Select+X menu, Select+Start exit, and return to
  ES-DE. Armada's privileged controller tool was unavailable noninteractively,
  so `/etc/armada/controller.conf` remains absent. The approved user-scoped
  `es-de-desktop-autostart-launch.sh` instead selects `xbox-series` through
  InputPlumber D-Bus, waits for virtual `js1`, validates the canonical
  launcher's AppImage path, and executes it. This keeps
  `armada-es-de.desktop` as the custom/official selection point and leaves
  Gaming Mode's system default unchanged. Failure exits to KDE. A 2026-10-15
  reboot confirmed the wrapper, `js1`, and fresh ES-DE controller detection;
  the owner then verified that the rebooted launcher was fully responsive.
  Backup:
  `~/retroid-pocket-backups/controller-autostart-20261015-041827`.
- ALSA exposes playback and a capture PCM on card `AYN-Odin2`, but the installed
  HiFi UCM profile defines zero capture sources. Consequently PipeWire exposes
  no microphone to applications.
- Heroic Games Launcher provides the observed Epic/GOG integration. Firefox,
  Bazaar, Podman, Distrobox, and Waydroid are installed; Waydroid is not
  initialized, Distrobox has no containers, and there are no Flatpak apps.
- The initial inspection found no Linux frontend or emulators. Later on
  2026-10-14, a user-scoped trial installed ES-DE 3.5.0, ARMSX2
  nightly-20261011, and RetroArch 1.22.2. Armada's custom ES-DE mappings are
  present. ES-DE completed first startup with the Freedreno FD740 OpenGL
  renderer at 1920x1080/120 Hz, detected both playback devices, and parsed the
  custom mappings. Representative Game Boy, Game Boy Color, NES, SNES, Mega
  Drive, GBA, N64, PlayStation, PSP, and PS2 workflows subsequently passed.
  On 2026-10-16 the expanded 454-file / 70,134,952,583-byte curated ROM tree
  was synchronized over USB NCM/SFTP and every source path, size, and SHA-256
  matched Armada. This did not add a broader BIOS collection. Twelve Steam
  launchers and four PSP support/save files remain intentional device-managed
  destination-only files.
- Armada has no automatic MTP or ADB interface, but its dual-role USB
  controller and ConfigFS gadget support can expose a runtime-only NCM network.
  The tracked `rp6-usb-transfer.sh` helper binds `a600000.usb`, assigns Armada
  `169.254.77.1/16`, and leaves Windows to self-assign its link-local address.
  Windows enumerated `UsbNcm Host Device`; TCP/22, key-based SSH, and a
  checksum-matched SCP transfer were verified over the cable. The helper does
  not persist across reboot, route traffic, or share Wi-Fi.
  A desktop launcher gives controller/touch users a graphical `pkexec` prompt
  and enables or restarts the gadget. On 2026-10-16 repeated cold SSH connects
  occasionally timed out even though NCM stayed up and ping remained healthy;
  keeping an ICMP heartbeat active stabilized the import session. The ensuing
  7.70 GiB SFTP upload completed with no retry. This is an observed workaround,
  not a confirmed root-cause fix.
  The Windows-side `sync-roms-over-usb.ps1` helper performs content-aware,
  resumable SFTP batches and full SHA-256 verification. Uploads use a marked
  temporary path followed by an atomic rename so a USB re-enumeration cannot
  masquerade as a complete ROM.
- Detailed measurements, comparison, and follow-up gates are in
  `armada-inventory-2026-10-14.md`.

## Android versus Armada evaluation

The owner is considering whether Armada could replace Android as the primary
environment, which could remove the need to purchase an Android-only frontend.
The comparison must cover the complete daily workflow rather than emulator
compatibility alone.

### Android advantages currently observed or reported

- Considerably faster path from power-on to playing a game.
- Retroid's stock interface is immediately usable with the integrated controls.
- The built-in microphone is available for normal applications.
- RetroArch 1.22.2 with PCEE2 and Vulkan successfully runs the tested PS2 game.
- Android applications and the stock Retroid hardware integration remain
  available.

### Armada friction currently reported

- Longer boot time.
- Boots into Steam game mode first, adding a step before reaching KDE desktop.
- Built-in microphone support is missing or not routed correctly.
- General desktop/work application behavior has not yet been evaluated on the
  installed release.

### Live Armada inspection plan

The first Linux pass is read-only and should record:

1. Armada release, image/channel, Fedora base, kernel, boot parameters and
   update state.
2. Boot timing (`systemd-analyze`) and the services or devices dominating the
   critical path.
3. Display manager/session configuration and the supported method for choosing
   Steam game mode versus KDE desktop at boot.
4. Audio hardware, ALSA cards, PipeWire/WirePlumber nodes, UCM profiles,
   microphone controls and relevant kernel logs.
5. GPU/Vulkan/OpenGL stack, controller exposure, suspend/resume, networking,
   Bluetooth, storage and battery integration.
6. Installed game launchers, emulators, compatibility layers and frontend
   customization options.
7. Feasibility of work applications, conferencing/browser microphone access,
   package/container mechanisms and persistence across system updates.

Record measured boot timings and hardware tests separately from upstream
claims. No package, service, boot-target, audio-routing, or update changes
should be applied until this baseline and a rollback path exist.

## Architectural constraints

### Boot and storage safety

Armada's upstream documentation describes the project as prototype software
and warns that installation involves bootloader changes with a risk of device
or data damage. Any work involving ABL, boot slots, partition tables, internal
installation, or SD-card imaging therefore needs:

1. Current upstream instructions for this exact device and release.
2. A verified backup/recovery path.
3. Explicit owner approval.
4. Power and storage checks before execution.

Android internal storage and the Armada SD card are separate failure domains,
but bootloader-level changes can affect access to both boot paths.

### Software compatibility

The Pocket 6 is ARM64. Armada combines native ARM64 components with translation
layers for PC software, so game compatibility and performance are workload-
specific. Do not treat a successful Steam login as proof that every x86 game,
anti-cheat system, launcher, or Windows dependency will work.

### Android RetroArch and PS2

RetroArch package and user-data locations observed on this device are:

```text
Package:          com.retroarch.aarch64
Config:           /storage/emulated/0/Android/data/com.retroarch.aarch64/files/retroarch.cfg
System/BIOS:      /storage/emulated/0/RetroArch/system
PS2 BIOS:         /storage/emulated/0/RetroArch/system/pcsx2/bios
Playlists:        /storage/emulated/0/RetroArch/playlists
Logs:             /storage/emulated/0/RetroArch/logs
Private cores:    /data/user/0/com.retroarch.aarch64/cores
```

The former LRPS2 Android core produced a native `SIGSEGV` during driver
initialization. This was independent of the BIOS: the core had already found
the BIOS and created memory-card files. The replacement PCEE2 core is an
Android ARM64 build based on PCSX2. It accepted the existing PCSX2 directory
layout, found the USA v1.60 BIOS, mounted the v3.00 ISO, and initialized Vulkan
on the Adreno GPU. The PS2 playlist and recent-history entry explicitly point
to `pcee2_libretro_android.so` to prevent RetroArch from choosing PPSSPP or
LRPS2 for the shared `.iso` extension.

The PCEE2 log emits harmless warnings about desktop keyboard bindings and
missing optional BIOS `rom1`/`rom2` modules. The required BIOS was found and
the game booted. PS2 memory-card files currently report as unformatted; a game
may offer to format them on first save.

The pre-upgrade Android data and old APK are stored locally under
`backups/retroarch-2026-10-14-before-upgrade/`. That directory, downloaded
installers, ROMs, and BIOS files must remain untracked.

### Audio and microphone

Do not generalize a working Odin microphone patch to the Pocket 6 without
checking the device tree, codec/card topology, firmware, UCM/routing policy,
and the installed kernel/package versions. Capture non-sensitive diagnostics
before proposing a change.

The 2026-10-14 inspection localizes the present failure above the kernel PCM:
ALSA card 0 exposes `MultiMedia3 Capture` at `hw:0,2`, but the active UCM HiFi
profile provides no capture device, and PipeWire consequently reports zero
input sources. The installed Odin2 `HiFi.conf` has a headset capture block
commented out and no internal-microphone block. PR #432's stable-source route
manager is therefore relevant, but the RP6's physical DMIC/ADC route must be
verified before adapting it.

A reversible user-level prototype created
`alsa_input.platform-sound.rp6_internal_mic` directly from `hw:0,2` and applied
PR #432's Odin 2 route (`SWR_MIC7` / `DMIC3`). The source opened but delivered
zero samples. A direct ALSA test then failed with `pcm_read: Input/output error`
even after PipeWire was stopped and a valid hardware period/buffer was used.
The PCM reports a minimum period of 1920 frames, so the prototype's original
1024-frame request was also invalid, but correcting that did not resolve the
driver/DSP failure.

The running kernel loads the device-specific RP6 ADSP image from
`qcom/sm8550/retroidpocket/rp6/adsp.mbn`, ruling out the old Odin 2 firmware
fallback as the immediate cause. The prototype was rolled back: its PipeWire
fragment was removed, the captured baseline mixer values were restored, all
three user audio services are active, and the normal speaker/headphone sinks
remain present. No audio file was retained. The next reliable investigation is
to apply the stock Android route below with a newly captured Linux mixer
baseline and rollback instead of guessing further Odin controls.

The Android 13 vendor configuration and a live Sound Recorder session identify
the RP6 route precisely. The active card is `kalama-qrd-snd-card`; its mixer
file is `/vendor/etc/audio/sku_kalama/mixer_paths_kalama_qrd.xml`. During an
ordinary `AUDIO_SOURCE_MIC` recording, AudioPolicy selected
`AUDIO_DEVICE_IN_BUILTIN_MIC` at address `bottom`, and the audio HAL logged
`Apply path: handset-mic`. That path expands to:

```text
TX_AIF1_CAP Mixer DEC0 = 1
TX DEC0 MUX             = SWR_MIC
TX SMIC MUX0            = SWR_MIC10
DMIC6 ChMap              = SWRM_TX3_CH3
DMIC6_MIXER Switch       = 1
DMIC7_MIXER Switch       = 1
```

Android's separate `speaker-mic` path uses `SWR_MIC6` with DMIC2/DMIC3. This
explains why the Odin 2 `SWR_MIC7`/DMIC3 recipe did not represent the RP6's
normal built-in microphone. Copies of the Android mixer and audio-policy files
are kept only in the ignored local `captures/` directory.

### ES-DE desktop input

ES-DE 3.5.0 initializes its renderer, audio, systems, and test library
correctly. The original empty-library run saw only a keyboard, but the active
InputPlumber path now exposes `Microsoft X-Box One Elite 2 pad`; ES-DE detects
that virtual controller and supports normal navigation and clean exit.

Linux exposes the intercepted physical `AYN Odin2 Gamepad` as `js0` and the
InputPlumber virtual Xbox pad as `js1`. RetroArch's udev backend has a separate
enumeration and sees the usable virtual pad as its only `Pad #0`, so
`input_player1_joypad_index` must remain `0`, not `1`. The matching built-in
autoconfiguration is vendor/product 045e:0b00. RetroArch is set fullscreen and
uses Select+X (the Pocket 6's top printed button) for its menu and Select+Start
to exit. Game Boy and Game Boy Color launches through Gambatte, controller
gameplay, state save/load, and return to ES-DE are verified. ES-DE's installed
ARM64 mapping selects Mesen by default for NES, current Snes9x for SNES, and
Genesis Plus GX for Mega Drive; all three are verified. RetroArch player 1 uses
analogue-to-D-pad mode 1 so the left stick duplicates D-pad input without
disabling the physical D-pad; the owner verified both inputs. ES-DE selects
mGBA for GBA and ParaLLEl N64 for Nintendo 64; both are verified. It selects
Beetle PSX for PlayStation. One complete CUE/BIN disc set launches and is
playable; menu/state/exit handling worked, while native memory-card persistence
is deferred because the selected game did not expose a save opportunity. No
PlayStation BIOS is present, so Beetle PSX uses OpenBIOS for the trial;
compatibility across the library remains unproven. ES-DE selects the Libretro
PPSSPP core for PSP. Its verified ARM64 core, Libretro system-file assets, and
one PSP image are staged; PPSSPP requires no PSP BIOS.
The first PSP run loaded the core and accepted the exit hotkey but rendered
black. Its ISO structure is valid. RetroArch had selected OpenGL and KWin logged
repeated atomic-commit failures, so PPSSPP now has a core-specific Vulkan
override; the global renderer remains unchanged. Vulkan rendered the same black
screen, so the renderer alone was not causal. The first minimalist ISO was
moved outside the scanned library into a recoverable backup and replaced by a
structurally valid conventional retail ISO. The replacement launched and
rendered correctly under Vulkan, demonstrating that the first ISO was a flawed
test selection rather than a PPSSPP/frontend failure. Temporary diagnostic
logging was then removed. The replacement's controls, RetroArch menu,
save/load state, clean exit, and return to ES-DE are owner-verified.

ARMSX2 2.8.3 uses `~/.config/ARMSX2` for its Armada data root. Its user-scoped
configuration points to an owner-provided, validated USA v1.60 BIOS and maps
InputPlumber's SDL controller 0 as a DualShock 2. A `~/.local/bin/armsx2`
wrapper adds batch/fullscreen flags so shutting down the VM returns cleanly to
ES-DE. One hash-verified PS2 ISO completed an owner-verified end-to-end test:
graphics/audio, all mapped controls, pause menu, save/load state, clean exit,
and return to ES-DE work.

The Pocket 6's printed face-button layout is X top, B bottom, Y left, and A
right. InputPlumber presents Xbox-style positional labels to software, so
documentation and UI instructions should use the physical printed labels.

### ES-DE collection-only home

Stock ES-DE 3.5.0 can expose custom collections as separate systems or place
them in a grouped collections system, but its normal configuration does not
hide the source platform systems while retaining their games. The owner wants
only mixed franchise/genre collection tiles on the home carousel. The tracked
`scripts/armada/es-de-3.5-collections-only.patch` therefore adds the opt-in
`CollectionOnlySystemView` setting. When enabled and at least one custom
collection exists, SystemView, startup selection, quick next/previous system
navigation, random-system selection, and the visible-system identifier all use
only custom collection systems. Source systems remain loaded for launching,
scraping, metadata, and collection editing. If no custom collection exists,
the view falls back to the normal systems list.

The patch is pinned to upstream ES-DE 3.5.0 commit
`50e4b600ae533d772bae3ff880d11a09b05dbe84` and is built as an ARM64 AppImage
inside a disposable Ubuntu 24.04 Podman container. This keeps build dependencies
out of Armada's immutable host image. The current artifact is installed at
`~/Applications/ES-DE-collections-only.AppImage` with SHA-256
`713b1dd6a15abe5db93a06b3790a639596e0c41d0f4b54d249df313715286201`.
The official artifact remains at `~/Applications/ES-DE.AppImage` with SHA-256
`b6d34657842db89628d5bc42ed465b605108b45cb1d16b15332d6c9f60136a4b`.
Only `~/.local/share/applications/armada-es-de.desktop` selects between them;
`scripts/armada/activate-esde-collections-only.sh` performs a backed-up switch.

Custom membership files live under
`~/ES-DE/collections/custom-*.cfg`, and
`scripts/armada/configure-esde-collections.py` reproducibly creates 21
overlapping franchise and genre collections. After the 2026-10-16 PS2 import,
there are 217 visible logical launch entries and 443 memberships. Support
tracks/descriptors behind PlayStation launch entries are not counted
separately. Counts are GTA Games 6, Zelda 5, Gargoyles Quest 3, Action 74,
Action RPG 39, Adventure 52, RPG 66, Tactical RPG 3, Strategy 9, Shooter 32,
Shoot 'em Up 16, Platformer 66, Beat 'em Up 7, Fighting 2, Racing 12, Sports 6,
Pinball 8, Puzzle 24, Rhythm 3, Simulation 6, and Party & Casual 4. The expanded
library's no-metadata scrape succeeded for 29 of 34 entries. Cave Story and
OpenTyrian were the only skipped logical games and use manual metadata plus
artwork extracted from their own PSP EBOOT files. Dustline, its Engine Lab,
and SNES Prince of Persia retain verified manual metadata. All 217 logical
entries have descriptions and genres, 206 have ratings, and ES-DE has 872
media files totaling 360,110,108 bytes.

The Steam source system is loaded internally but remains absent from the home
carousel under `CollectionOnlySystemView`. Twelve installed games are
represented by copied Linux `.desktop` launchers in `~/ROMs/steam`; those
launchers delegate to `steam://rungameid`, so ES-DE neither copies nor manages
game payloads. `scripts/armada/import-steam-esde.py` reads only installed local
manifests that have matching Steam-generated shortcuts, obtains public Store
metadata and screenshots, prefers Steam's local 600x900 library cover cache,
and writes the `steam` gamelist/media tree. It preserves favorite/play history
on reruns and creates a complete Steam-tree rollback first. GRID (app 12750) is
delisted and therefore uses an explicit metadata fallback plus cached artwork.
The collection generator treats `.desktop` as the Steam launch extension and
classifies these entries into the same overlapping categories as ROMs. No
storefront tile is exposed.

The user-scoped KDE autostart preflight starts `/usr/bin/steam -silent` with
`nohup` immediately before replacing itself with ES-DE. The start is
asynchronous: ES-DE does not wait for Steam initialization, and the original
Steam-generated `steam://rungameid` launchers remain unchanged. This warms the
client while the user browses, avoids presenting the normal Steam library
window, and keeps Steam responsible for authentication, compatibility setup,
updates, and game lifetime. Both processes remain in the same transient user
service/cgroup, so stopping the managed frontend session also stops its warmed
Steam client.

Stock ES-DE marks the Linux Steam system command `%RUNINBACKGROUND%`. The Steam
URI handler returns before downloads, compatibility preparation, or the game
process complete, which makes ES-DE interactive and allows a second unrelated
launch. A custom user-level `steam` system definition removes that background
marker and calls `scripts/armada/launch-steam-game.sh` with the selected desktop
file. The wrapper extracts only the app ID, holds an exclusive per-user `flock`,
submits the unchanged `steam://rungameid` request, and follows new records in
Steam's local `gameprocess_log.txt`. It returns when Steam removes the app ID
from its running list; immediate compatibility-session release covers a cancelled
or failed pre-process launch. ES-DE therefore owns one foreground launch from
request to exit without owning the game payload or Steam provider state.
`scripts/armada/configure-esde-steam-launch-guard.py` installs or rolls back the
custom system entry.

A foreground ES-DE launch removes its own fullscreen surface while waiting. If
a Steam title requests a decorated window, Plasma's panel is therefore exposed
around it. During each guarded launch, `launch-steam-game.sh` dynamically loads
`force-steam-game-fullscreen.js` through KWin's user-session scripting API. The
script matches the Proton/Steam `steam_app_*` resource class rather than generic
new windows, explicitly activates the game, removes its decoration, sizes it to
the output geometry, and keeps it above Plasma's panel. This provides
borderless-fullscreen presentation without relying on a title's sometimes
unreliable true-fullscreen transition. It is unloaded by the wrapper's exit
trap, so the policy does not affect later desktop applications or Steam prompts.

Custom collection game lists set `FavFirstCustom=true` and use the default
`name, ascending` sort. Favorites therefore form an alphabetical block before
the alphabetical non-favorite block, and ES-DE reorders the view when X
changes an entry's favorite state.

`scripts/armada/es-de-3.5-global-search.patch` adds a process-local query above
the existing per-system `FileFilterIndex` state. R3 opens the standard ES-DE
text editor from either SystemView or a GamelistView; L3 continues to use the
existing random-entry action. ICU NFD normalization removes combining marks,
folds case, and treats punctuation as token boundaries. Every normalized query
token must occur in the normalized display/sort title, in any order. The query
is ANDed with ordinary ES-DE filters without resetting them. System visibility
then derives from whether each custom collection has a matching game.

`scripts/armada/es-de-3.5-global-search-menu-scale-fix.patch` keeps search-only
`TextComponent` instances out of `ViewController` construction. That singleton
is created before `Window::init()` establishes display dimensions; constructing
text there initialized ES-DE's static standard font sizes at the three-pixel
minimum and made every subsequent menu unreadable. The overlay text is now
allocated during `preload()`, after the renderer is initialized. Search refresh
also skips theme and navigation-sound reloads while preserving existing filters.

If a query empties the open collection, ViewController rebuilds that gamelist
in place and does not select another system. On return, SystemView omits that
collection. A global miss is an explicit modal-like zero-results state which
accepts R3 to change or clear the query and blocks navigation underneath. The
query is intentionally static process state rather than a setting, so restart
clears it. The active artifact SHA-256 is
`713b1dd6a15abe5db93a06b3790a639596e0c41d0f4b54d249df313715286201`;
the immediately preceding artifact is in
`~/retroid-pocket-backups/esde-carousel-steam-silent-20261015-224819+0300`.

`scripts/armada/es-de-3.5-grid-paging.patch` extends the same pinned build so
left/right shoulder input advances a grid by its calculated visible page size.
The retained `scripts/armada/es-de-3.5-grid-row-navigation.patch` changes vertical
viewport tracking to scroll only when the cursor would leave the visible top
or bottom row. Reversing direction therefore traverses the other visible row
before moving the viewport. These grid behaviors remain available to older
theme variants but are inactive in the selected carousel.

`scripts/armada/es-de-3.5-carousel-five-jump.patch` extends a horizontal game
carousel so Left/Right retains native one-item movement while Up/Down and
L1/R1 move five. The reversible theme installer copies the stock Linear theme into
`~/ES-DE/themes/rp6-visual-grid-es-de` and overlays a custom `rp6Grid` variant.
That variant keeps Linear's carousel layout but applies its polished
black-and-gold SVG background and gold accents to both the collection home and
game views. Game views add a smaller framed selected screenshot or miximage
near the top, a large game name, and a centered horizontal carousel of five
covers. Native carousel scaling makes the selected center cover largest, with
a symmetric linear size falloff for neighboring and outer covers.
`QuickSystemSelect` is set to `disabled` while the variant is active because
`GamelistBase` otherwise intercepts shoulder input before the carousel; B
remains the route back to the collection carousel. The carousel theme uses
public ES-DE elements; only the five-item Up/Down and shoulder jumps require
the source patch.

The public Linux ES-DE source is MIT-licensed and can be forked. Its SDL input
manager contains mobile touch integration points, but the referenced
`InputOverlay.cpp` and `InputOverlay.h` implementation is not present in the
public repository; the official FAQ describes the Android port as partially
closed source. A Linux fork could implement a new touch layer, but it cannot
simply enable the existing Android overlay. A small virtual-control or gesture
layer would be much less work than adding direct hit-testing and scrolling to
every ES-DE view and dialog.

### Proposed custom frontend

A Retroid-specific frontend is a viable fallback if ES-DE cannot deliver the
required controller and touch experience. The proposed shape is a native ARM64
Qt Quick/QML interface, SDL2 controller input, a small C++ launcher/indexer,
and SQLite metadata. RetroArch and standalone emulators continue to perform all
emulation. The first prototype must prove controller navigation, direct touch,
one safe RetroArch launch, focus restoration, and exit-to-KDE before building
the full scanner or metadata experience.

The proposal and alternatives are recorded in
[`ADR-001`](docs/adr/ADR-001-retroid-specific-game-frontend.md). Its status is
**Proposed**. The successful ES-DE controller and Game Boy trial means a custom
frontend is not currently required; retain the proposal for Linux touch or
deeper UI behavior that configuration and theming cannot provide.

## Authoritative and useful upstream references

- [Armada repository](https://github.com/armada-os/armada)
- [Armada documentation](https://armadaos.dev/)
- [Armada releases](https://github.com/armada-os/armada/releases)
- [Armada issues](https://github.com/armada-os/armada/issues)
- [Armada pull requests](https://github.com/armada-os/armada/pulls)
- [Pocket 6-labelled Armada issues](https://github.com/armada-os/armada/issues?q=is%3Aissue%20label%3A%22device%3A%20retroid-pocket-6%22)
- [Open PR #432: automatic microphone routing on AYN Odin 2](https://github.com/armada-os/armada/pull/432)
- [Draft PR #237: start Steam reliably in Desktop Mode](https://github.com/armada-os/armada/pull/237)
- [Armada ES-DE guide](https://armadaos.dev/emulation/es-de/)
- [ES-DE official site and downloads](https://es-de.org/)
- [ES-DE licensing FAQ](https://gitlab.com/es-de/emulationstation-de/-/blob/master/FAQ.md)
- [ES-DE user guide](https://gitlab.com/es-de/emulationstation-de/-/blob/master/USERGUIDE.md)
- [ES-DE public input manager](https://gitlab.com/es-de/emulationstation-de/-/blob/master/es-core/src/InputManager.cpp)
- [Qt Quick input handlers](https://doc.qt.io/qt-6/qtquickhandlers-index.html)
- [Armada kernel patch provenance](https://github.com/armada-os/armada/blob/main/packages/kernel/PATCHES.md)
- [ROCKNIX repository](https://github.com/ROCKNIX/distribution)
- [RetroArch documentation](https://docs.libretro.com/)
- [RetroArch Android downloads](https://www.retroarch.com/?page=platforms)
- [PCEE2 libretro core](https://github.com/WizzardSK/pcee2-libretro)
- [Libretro Android ARM64 nightly cores](https://buildbot.libretro.com/nightly/android/latest/arm64-v8a/)
- [Android Debug Bridge documentation](https://developer.android.com/tools/adb)
- [Linux USB gadget ConfigFS documentation](https://docs.kernel.org/usb/gadget_configfs.html)
- [Microsoft USB NCM connection guidance](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/factoryos/connect-using-usb-ncm?view=windows-11)

Links and PR states are time-sensitive. Re-open them and verify current status
before using them as the basis for a device change.
