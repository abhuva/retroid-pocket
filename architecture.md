# Retroid Pocket 6 system context

Last reconciled: 2026-10-17 (Europe/Berlin)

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
|-- D:\ROMS                 canonical full ROM collection
|-- retroid-pocket\
|   |-- ROMs\_inbox         intake/staging only
|   `-- documentation and deployment tooling
|-- Android Platform Tools / ADB
|-- OpenSSH client
`-- Native USB NCM host driver
```

The two device operating systems are alternative boot environments. A tool or
service observed in one must not be assumed available in the other.

## Game-library topology

The game collection has three deliberately separate layers:

1. `D:\ROMS` is the owner's canonical full collection on the Windows management
   PC. On 2026-10-17 its root was observed with the platform directories `gb`,
   `gba`, `gbc`, `megadrive`, `n64`, `nes`, `ps2`, `psp`, `psx`, and `snes`.
   This is a location/topology observation, not a fresh content audit.
2. Android and Armada are deployment targets. Their installed ROM trees are
   curated subsets sized and configured for the device. A title may be removed
   from either target while remaining part of the canonical collection, and a
   title in the canonical collection need not be deployed to the Retroid.
3. This repository is the notebook and automation layer. Its ignored
   `ROMs\_inbox` remains the intake location for new material, but it is not a
   second full library. Accepted items should be verified and sorted into the
   matching platform folder under `D:\ROMS`; copying to Android or Armada is a
   separate, explicit deployment operation.

Do not use a device-to-PC mirror or synchronization mode that interprets a
smaller Retroid subset as authority to delete canonical files. Likewise, do not
infer that deleting a device copy removes a title from the owner's library.
ROM payloads remain outside version control.

Library tooling models collection membership separately from file placement.
At minimum, one logical game record can report four
independent states: present in the canonical `D:\ROMS` collection, waiting in
`ROMs\_inbox`, deployed to Android, and deployed to Armada. Hashes and verified
disc/title identities should link those states; a device-relative path must not
become the game's public repository identity. The Armada library inspector
remains a view of the deployed subset rather than a full-collection catalog,
while its manual collection draft uses opaque hashes of normalized logical
paths to identify membership without tracking private filenames.
The current USB synchronizer populates Armada from whichever source root is
explicitly supplied and is not yet a selection manager for the three layers.

### Local Armada library-inspector data flow

`tools/library-inspector` is a localhost-only Windows/Python dashboard, not a
service installed on the Retroid. It starts from a versioned snapshot under its
ignored `.cache` directory, so ordinary browsing and artwork requests do not
contact Armada. The default launcher therefore works while the device is
offline; `-RefreshOnStart` or the dashboard's **Refresh from device** action is
required to open the saved SSH route.

An explicit refresh runs a read-only exporter on Armada. The exporter reuses
the tracked logical-ROM scanner, reads ES-DE gamelists and custom collection
files, checks deployed game-file presence, and returns a catalog plus a media
manifest containing device-relative paths, sizes, and modification times.
Referenced artwork that is not already mirrored is transferred in bounded tar
batches. The PC verifies each file's size and activates the new catalog with an
atomic rename only after the complete media manifest is present. Until then,
the prior catalog and its media remain active; a failed or interrupted refresh
must not invalidate that prior snapshot. Media cache identities include path,
size, and modification time, and stale identities are removed only after a
successful activation.

The HTTP listener defaults to `127.0.0.1:8765`. Snapshot contents may include
game filenames and metadata, and the full-resolution artwork mirror is
sizeable, so the entire cache stays local and excluded from version control.

Manual collection membership is stored separately in the tracked
`scripts/armada/esde-collections.json` manifest. The manifest contains ordered
collection names and opaque SHA-256 game keys; it contains no ROM filenames.
The inspector overlays this local draft on the cached catalog, so creating,
renaming, reordering, deleting, and changing membership is immediately
previewable without contacting Armada. The former title/genre rule classifier
is retired.

Collection publishing is a distinct localhost-only mutation route and does not
share the refresh or ROM-deployment controls. It requires an explicit browser
confirmation, resolves every opaque key against the current device snapshot,
verifies the SSH target is a Retroid Pocket 6, refuses to run while ES-DE is
active, backs up settings and all current collection files, writes the complete
draft, validates it, and then refreshes the snapshot. An unresolved game key
blocks publishing.

The Library sync view adds a second ignored cache,
`.cache/library-index.json`. The local and remote sides reuse the tracked
logical-ROM scanner. They record path, platform, size, modification time,
and SHA-256 locally; the browser API removes hashes and modification times from
its public comparison payload. Exact hashes within a platform match renamed
deployments, while unmatched same-relative paths are reported as content
differences. Steam launchers and other noncanonical storefront sources are
excluded from this comparison. "Missing from canonical" means Armada-only;
canonical-only content is "Not deployed," not an error.

Comparison is explicit because its first pass must read both complete ROM sets.
Later passes reuse a digest only when path, size, and modification time are all
unchanged. A 2026-10-17 Fedora 44/AArch64 comparison observed 207 exact matches,
zero canonical-only logical games, two Armada-only PS3 games, and zero
same-path mismatches. No transfer or removal was performed during validation.
Later on 2026-10-17, a separate owner-approved reconciliation used only the
USB-NCM endpoint at `169.254.77.1` to copy `Terraria.iso` and `Skyrim.iso` into
`D:\ROMS\ps3`. Each download was staged under a temporary name, checked for
the expected size and cached Armada SHA-256, and renamed only after validation;
the Armada sources were retained. A local follow-up comparison reported 209
exact matches, zero canonical-only games, zero Armada-only games, and zero
same-path mismatches.
The scan also exposed and corrected an older classifier rule that discarded
`.bin` globally; only PSX track `.bin` files are now excluded, so the canonical
Mega Drive `.bin` title is a logical game.

Mutation routes are absent from the normal workflow unless the server starts
with `--enable-library-changes` (PowerShell `-EnableLibraryChanges`). Even then,
only GB, GBC, GBA, NES, SNES, Mega Drive, and N64 receive automatic actions.
PSX, PSP, PS2, and PS3 remain comparison-only because their companion files,
emulator setup, or title-specific launch configuration may need a coding-agent
workflow. A random per-process token, required JSON content type, localhost
binding, an exclusive operation lock, pre-operation rehashes, atomic upload
names, and post-transfer SHA-256 checks protect mutating requests.

Deploy preserves the selected canonical relative path and refuses existing
destinations. Download stages verified Armada-only content under ignored
`ROMs/_inbox/from-armada`; it never writes directly into `D:\ROMS`. Remove is
available only for an exact canonical/deployed hash match, requires an explicit
browser confirmation, revalidates the canonical recovery copy and deployed
payload, and refuses to run while ES-DE is active. These first-generation file
operations deliberately do not edit ES-DE gamelists, metadata, artwork, or
custom collections. Custom collections change only through the separate manual
draft publisher described above.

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
- Follow [Armada issue #738](https://github.com/armada-os/armada/issues/738)
  for maintainer guidance on the RP6 microphone; the WCD938x DAPM graph is
  captured and the mixer/DTB hypotheses are exhausted.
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
  nightly-20261011, and RetroArch 1.22.2. ARMSX2 was subsequently updated to
  stable 2.9 on 2026-10-27 and 3.0.4 on 2026-12-21. The latter update
  also replaced all eight Libretro cores and refreshed PPSSPP assets.
  Beetle PSX now skips the OpenBIOS boot animation to avoid a black screen.
  See [the update record](emulator-update-2026-12-21.md).
  The subsequent [profile deployment](emulator-profiles-2026-12-21.md)
  added three ARM64 cores, bringing the installed count to eleven.
  Custom Linux ARM system commands select Beetle PSX HW and Mesen 2.
  SNES uses per-game bsnes metadata for three titles. Keep per-game
  emulator selection enabled and preserve these commands during rebuilds.
  RetroArch sorts saves by core. The 11 HW memory cards were copied once
  and now evolve separately. PPSSPP and Beetle PSX HW have Vulkan overrides.
  Four ARMSX2 serial/CRC profiles set the GS multiplier without changing
  global rendering, blending or touch settings.
  Armada's custom ES-DE mappings are present. ES-DE
  completed first startup with the Freedreno FD740 OpenGL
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
- Built-in microphone capture still fails: direct ALSA, PipeWire, and Firefox
  receive a fixed startup transient followed by zeros.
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

### Armada native PlayStation 3 path

The PS3 trial uses RPCS3's official ARM64 AppImage with a sibling `.home`
directory, isolating its firmware, configuration, caches, and saves from the
rest of the Armada account. RPCS3 v0.0.43-20311-17543d27 detects Turnip on the
Adreno 740 and boots the verified Terraria BLUS31537 disc with firmware 4.93.
The canonical private image is `~/ROMs/ps3/Terraria.iso`. A custom `ps3`
system definition calls `~/retroid-pocket-tools/launch-rpcs3-game.sh` without
ES-DE's background marker. RPCS3 therefore remains the foreground child until
it closes, after which ES-DE resumes normally. Collection-only mode keeps the
platform tile hidden while exposing Terraria through Action and Adventure.

InputPlumber presents the integrated controls to SDL 3 as one real device named
`Xbox Series X Controller`; RPCS3 appends an instance number in its persistent
profile key, making the required identifier `Xbox Series X Controller 1`.
Current RPCS3 SDL profiles use positional face-button names: Square=`West`,
Cross=`South`, Circle=`East`, and Triangle=`North`. Xbox letter names silently
left those four bindings ineffective while directions and Start continued to
work. The corrected mapping was owner-verified through Terraria's license
agreement on 2026-10-16. RPCS3's current input format separates alternative
bindings with commas and simultaneous buttons with ampersands, so the PS button
is `Back&Start,Guide`: Select+Start or Home/Guide opens the emulator's PS menu.
See RPCS3's upstream
[`pad_config.cpp`](https://github.com/RPCS3/rpcs3/blob/master/rpcs3/Emu/Io/pad_config.cpp)
and
[`sdl_pad_handler.cpp`](https://github.com/RPCS3/rpcs3/blob/master/rpcs3/Input/sdl_pad_handler.cpp).
Frontend launch, in-game controls, clean exit, and return to ES-DE were
owner-verified on 2026-10-16. Full gameplay, performance, and save behavior
remain open trial gates.

ES-DE's first post-integration cold start exposed a UI-readiness ambiguity: its
fullscreen surface was visible while window creation was still blocked, and
input setup did not occur until roughly 208 seconds later. The complete startup
time was 212.299 seconds. Process existence and a visible surface are therefore
not sufficient readiness checks; use the `Finished loading theme` log event.

Skyrim BLUS30778 uses the same foreground launcher and global RP6 controller
profile as Terraria. Its current RPCS3 database configuration is deliberately
isolated in `custom_configs/config_BLUS30778.yml` and enables only
`Video.Write Color Buffers`. RPCS3 resolves title configurations as
`custom_configs/config_<TITLE_ID>.yml`; see upstream
[`system_utils.cpp`](https://github.com/RPCS3/rpcs3/blob/master/rpcs3/Emu/system_utils.cpp).
The 2026-10-16 compatibility export classifies BLUS30778 as Ingame and lists
update 1.09. The first v1.00 boot compiled its PPU modules but then stalled
before rendering: RPCS3 recorded no RSX submissions and six SPU workers remained
busy without meaningful storage activity. Sony's cumulative v1.09 package was
then authenticated through the Sony manifest and independently matched against
RPCS3's signed update database before installation. RPCS3 stores it separately
from the disc under the portable home's `dev_hdd0/game/BLUS30778`; its PARAM.SFO
reports `APP_VER=01.09`, `CATEGORY=GD`, and `PS3_SYSTEM_VER=04.0000`. Removing
that title directory rolls back the update without touching the ISO. The first
v1.09 boot built a distinct executable cache, but after those writes stopped it
reproduced the v1.00 failure: six SPU workers remained saturated, the progress
window slept with a full bar, no real I/O occurred, and no graphics were
submitted. This rules out a missing title update as the cause.

An isolated 2026-10-16 test then applied RPCS3's title-specific
`Core.Use LLVM CPU` override, first as `cortex-x1` and then as `cortex-a55`,
with a fresh v1.09 cache for each target. Both builds completed all 190 title
PPU objects and roughly 59,500 SPU blocks before reproducing the same six-core
saturation and no-RSX state. The original `Write Color Buffers`-only config,
v1.09 `cortex-x3` cache, and active shared cache were restored. The ARMv9 CPU
target workaround is therefore not effective for native RPCS3 on this Pocket 6
build. Details and rollback evidence are in
`rpcs3-skyrim-llvm-cpu-trial-2026-10-16.md`.

A later boot under the restored normal configuration invalidated the narrower
claim that Skyrim never reaches graphics on this device. The game displayed its
autosave warning, installed game data, loaded trophies, read the Bethesda logo
video, started audio, and submitted/compiled RSX programs. Turnip then returned
`VK_ERROR_DEVICE_LOST` at 5:20 while live SPU and graphics compilation were
still active. RPCS3 terminated the RSX thread as an unrecoverable error; no log,
RSX, or storage progress followed. The process again required KILL, while ES-DE
survived. Preserve the resulting caches and installed game data for any single
reproducibility retry. Details are in
`rpcs3-skyrim-rendering-boot-2026-10-16.md`.

That unchanged reproducibility retry reused the installed game data and stayed
active for 10:03. RPCS3 continuously advanced its log, storage counters, and
RSX work beyond the previous 5:20 failure point; neither device loss nor a
Vulkan wait timeout occurred. It then cleared objects, unloaded the ISO, and
closed through `main_window::closeEvent` with `force_quit=0`, leaving ES-DE
running. This makes the first Turnip failure nondeterministic. Repeated invalid
transform-register warnings remain visible in the live RSX log. The owner
watched the complete opening cutscene, reached interactive gameplay, verified
camera/look input, and intentionally closed the emulator. Music intermittently
stuttered under load, and objects frequently showed a grey patterned overlay
that appeared stronger in shaded areas. A shadow-mask explanation is plausible
but unconfirmed, and no causal link to the transform-register warnings has been
established. This is opening-sequence playability evidence, not a claim of full
game compatibility.

A cache-warmed unchanged run later sustained continued gameplay for 10:19 with
no device loss or Vulkan timeout. New RSX compilation fell sharply in familiar
scenes but resumed when entering new material. The shaded-region overlay
remained unchanged. A title-only Strict Rendering Mode comparison then remained
stable through 5:42 but did not alter the artifact. Invalid transform-register
warnings disappeared during static/loading periods and returned heavily in the
live scene under either rendering mode. The strict setting was rolled back;
these observations establish correlation with active scene rendering, not
causation.

Phone photos captured the artifact as a high-contrast stippled/posterized mask
that follows shaded pixels across different source materials while leaving lit
regions comparatively normal. This narrows the likely fault to the
shadow/depth/multisample render path rather than texture addressing. However, a
title-only `MSAA: Disabled` diagnostic introduced a separate severe regression:
the interactive loading screen never entered gameplay by 6:52, versus roughly
3:16 on the cache-warmed baseline. Stopping at 7:09 deadlocked the RSX/SPU join
and invoked RPCS3's fatal reporter. The baseline was restored without clearing
caches, so MSAA Disabled is ruled out as a usable workaround but did not provide
a visual A/B comparison of the original scene.

A separate title-only `Write Depth Buffer: true` diagnostic also failed before
an artifact comparison was possible. The interactive loading screen completed,
but the subsequent black transition continued with music through 5:35. RPCS3
performed no game-data reads after 3:50 and reported no Vulkan device loss or
wait timeout. Its shutdown then deadlocked and required termination of the exact
core process. The title config was restored and hash-verified against the
`Write Color Buffers`-only baseline without clearing caches. Write Depth Buffer
is therefore also ruled out as a usable Pocket 6 workaround.

A renderer-only A/B test then established that the shaded-region corruption is
backend-specific. With the same `Write Color Buffers` setting, RPCS3's OpenGL
backend created an OpenGL 4.6 Mesa 26.2.2 context on native `FD740 (freedreno)`,
reached gameplay, and eliminated the grey/stippled mask according to the owner.
The Vulkan/Turnip path is therefore the isolated source boundary; this does not
by itself distinguish a Turnip driver fault from an RPCS3 Vulkan-backend fault.
Freedreno lacks `GL_ARB_bindless_texture`, so RPCS3 logged shader failures and
fell back to its asynchronous recompiler, with temporary startup stutter.
OpenGL also failed to cover KDE's panel and left the desktop interactive. An
apparent black screen after clicking the panel was only a focus switch; returning
to Skyrim showed it had continued rendering normally.

An initial fullscreen workaround temporarily loaded a narrowly matched KWin
presentation script before starting Skyrim. That run stalled on the normal game
loading screen through 8:27 and required KILL. The successful plain OpenGL run
logged an initial 853x480 game surface, while the helper run logged 853x406
before OpenGL initialization. The helper was removed.

The replacement keeps RPCS3's own `--fullscreen` request and changes only the
Qt window-system backend for the canonical Skyrim image from native Wayland to
XCB. This lets Xwayland/KWin handle the fullscreen hint without an after-creation
resize. Terraria and other RPCS3 images remain on native Wayland. XCB produced
proper fullscreen presentation, but a first XCB run also logged 853x406 and
stalled while reusing the existing 212-file OpenGL pipeline cache. The geometry
was therefore not diagnostic and XCB was not the loading-stall cause.

Moving only Skyrim's OpenGL pipelines allowed the next default-mode run to enter
gameplay and rebuild all 212 files. It then segfaulted in shader worker `RSX.W2`
at 4:17 and froze. RPCS3 was configured for `Async Recompiler with Shader
Interpreter`; this mode attempted shaders requiring `GL_ARB_bindless_texture`,
which freedreno does not expose, and repeatedly fell back after compilation and
linkage failures. The title-specific setting was therefore changed to the exact
accepted enum `Async Recompiler (multi-threaded)` documented by the
[source for the installed commit](https://github.com/RPCS3/rpcs3/blob/17543d27/rpcs3/Emu/system_config_types.cpp#L518-L527).

With a fresh OpenGL pipeline directory and that non-interpreter mode, the owner
played through the complete intro and dragon sequence into the second load. The
run produced no bindless failures, RSX segfaults, or frozen-emulation markers,
built 502 pipeline files, and exited normally back to ES-DE. First-seen heavy
action still stuttered and briefly showed a visual artifact, which is compatible
with asynchronous shader compilation. The persistent Vulkan shaded-region mask
remained absent. A second launch reused all 502 pipeline files and completed
startup, loading, gameplay, exit, and return to ES-DE smoothly. It compiled new
scene shaders and expanded the cache to 621 files without a bindless failure,
RSX segfault, or frozen-emulation marker. This establishes the retained cache as
repeatable rather than a one-run workaround.

Asynchronous compilation still causes short-lived fallback or missing-shader
output when a new scene is encountered. The owner also sees subtle white
speckles in dark regions. This is a separate, lower-severity OpenGL defect; the
current evidence does not distinguish depth precision, antialiasing, or another
shader/backend cause. Previously tested `MSAA: Disabled` and `Write Depth
Buffer: true` both caused severe loading and shutdown regressions on Vulkan.
Those tests predated the renderer switch and do not determine either setting's
behavior with the stable OpenGL/non-interpreter configuration. Neither is part
of the stable baseline, but isolated OpenGL retests remain technically valid.

Dark Souls II BLUS41045 is the first cross-title test of that Pocket 6 finding.
RPCS3's live compatibility database classified the title as Playable on
2026-10-17 and offered cumulative update 1.10, but the initial trial deliberately
uses the disc version so an update does not become a second variable. Its
isolated `custom_configs/config_BLUS41045.yml` selects OpenGL and `Async
Recompiler (multi-threaded)` only; it does not inherit Skyrim's title-specific
`Write Color Buffers` setting. The foreground wrapper also selects Qt/XCB for
the canonical `~/ROMs/ps3/Dark Souls II.iso` so RPCS3's own fullscreen request
is handled the same way as the stable Skyrim OpenGL path. This is an informed
starting configuration, not evidence that Dark Souls II itself works on the
Pocket 6. Its first disc-version launch built the PPU cache, initialized video,
RSX, the draw-command thread, and initial SPU blocks, then remained black and
silent for five observed minutes. During that interval physical read bytes did
not advance and the log contained only periodic counters, while RSX, main PPU,
and one SPU thread remained active. This establishes a post-initialization tight
wait, not unfinished compilation, but does not isolate the responsible setting.
An unchanged warm-cache retry skipped the long PPU build and progressed through
the game's roughly 2.0 GB first-run data installation, offline-mode selection,
intro, and into brief controllable gameplay with graphics and audio. At emulator
time 7:29 it hard-froze immediately after RPCS3 logged a fatal SPU `Unknown STOP
code: 0x0`. The emulator process remained alive; no kernel OOM, GPU hang,
device-loss, or segfault event accompanied the freeze. TERM was again
ineffective, but killing only the exact core released fullscreen and left ES-DE
running. This establishes that disc 1.00 can boot on Linux ARM64/OpenGL but is
not stable on the Pocket 6. Performance, normal
saving/loading, and clean exit remain trial gates. The canonical Windows copy
and Armada copy share SHA-256
`7ea686b11b6ad5c6440871dc4e67e3fe36b12d428498412f78e5c36e9d39f737`.
See RPCS3's [BLUS41045 compatibility result](https://rpcs3.net/compatibility?g=BLUS41045).

The next test keeps that renderer/compiler baseline and changes only the game
revision. Sony's single cumulative BLUS41045 update is 1,485,944,944 bytes; its
package data region matched manifest SHA-1
`1444f1c8916fa507fe5dded5b23da2ad4b854e1f`. RPCS3 installed it separately at
`dev_hdd0/game/BLUS41045`, precompiled 248 PPU modules, and preserved the
title-specific config. Installed PARAM.SFO values confirm version 01.10 and
category GD. The separate `BLUS41045_INSTALL` first-run data and
`NPUB31358-GAME_000` save are not part of update rollback. Removing or moving
only the update directory while RPCS3 is closed restores the disc-version path.
The first 1.10 launch selected the update, passed early initialization and
video/audio setup, then logged the same fatal SPU `Unknown STOP code: 0x0` at
emulator time 3:10 with op `0x120000`. The still-running process became nearly
idle and retained a frozen window. Available memory remained about 4.3 GiB and
the kernel reported no OOM, GPU hang, device loss, or segfault, so 1.10 does not
resolve the title's current ARM64 emulation failure. As with v1.00, TERM was
ineffective and killing only the RPCS3 core left ES-DE intact.

The owner's current user-facing status for every PS3 trial is **not playable on
Armada**. Technical milestones such as boot, rendering, controls, brief
gameplay, or clean exit remain evidence for diagnosis; they do not override
that designation.

RPCS3's public compatibility database is platform-neutral and therefore cannot
by itself establish Linux ARM64 support. On 2026-10-16 its official ARM64 blog
and Raspberry Pi 5/Linux video were screened separately. They provide direct
Linux ARM64 gameplay evidence for God of War HD/Collection, Catherine, Naruto:
Ultimate Ninja Storm, OutRun Online Arcade, Hatsune Miku: Project DIVA F, and
Drakengard 3. Every listed media variant remained `Playable` in the live
database, but the showcase's Pi 5/V3D/OpenGL environment differs from this
Pocket 6/Turnip/Vulkan environment. Treat these as higher-confidence trial
candidates, not guaranteed compatibility. See
`rpcs3-linux-arm64-compatibility-screen-2026-10-16.md`.

### Armada native PlayStation Vita path

The user-scoped Vita trial uses Vita3K's official Linux AArch64 AppImage,
v0.2.1 build 4187 (`55f88cd1`). Its normal XDG configuration, cache, shared-data,
and VitaFS paths remain under the Armada user's home. Sony's 3.74 main and
pre-install packages plus the separate font package populate `vs0`, `pd0`, and
`sa0`; each download matched the MD5 value embedded in its Sony URL before
installation. The renderer remains Vulkan with GPU index 0 and Modules Mode
Automatic.

On this KDE Wayland session Vita3K's SDL frontend is not a usable launcher. Its
default Wayland path creates a Vulkan instance without
`VK_KHR_wayland_surface` and crashes; forcing SDL to X11 stalls during window
creation. The Qt frontend forced through XCB does work: it selected
`Turnip Adreno (TM) 740`, found the InputPlumber `Xbox Series X Controller`,
and advanced vitaSnake `GRZB00002` to Running. The durable wrapper therefore
uses `QT_QPA_PLATFORM=xcb` and the Qt frontend. The owner subsequently verified
rendered menu/game graphics, controls, and audio on the Pocket 6. A companion
input guard watches only the virtual Xbox controller's Select and Start events;
their chord asks KWin to close only Vita3K's Qt main window. Vita3K's native
exit confirmation is disabled because its default-No desktop dialog is not
controller-operable; the normal main-window close path still performs emulator
cleanup. The first prompt test required a forced stop before that change; the
revised helper then stopped both emulator processes and preserved ES-DE. The
known-working build remains pinned and its automatic startup update prompt is
disabled. Treat one owner-observed clean return as the remaining gate. See
`vita3k-armada-trial-2026-10-16.md`.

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

The 2026-10-14 baseline localized the original failure above the kernel PCM:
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

On 2026-10-15 a fresh Linux baseline was captured and the Android handset path
was translated to the controls exposed by Linux. Linux has no `DMIC6 ChMap`
control; its SoundWire channel mapping comes from the device tree, while the
codec driver exposes separate `DMIC6/7 Switch` port gates and
`DMIC6/7_MIXER Switch` DAPM gates. Selecting `SWR_MIC10`, changing `TX DEC0
MUX` from `MSM_DMIC` to `SWR_MIC`, and enabling those gates initially appeared
successful because whole-capture statistics contained non-zero samples.
Longer tests and final-second analysis proved that every variant emits only the
same fixed startup transient and then zeros. This occurs through direct ALSA as
well as PipeWire. Firefox obtained an active, uncorked stream from the correct
source, briefly showed the transient, and then received silence. Disabling
ALSA mmap and omitting the DMIC7 port did not change the result.

A 2026-10-15 source audit invalidated the proposed device-tree edit. The
WCD938x binding maps slave-port indices to Linux master-port numbers, while
Android's `SWRM_TX3_CH3` is a vendor logical channel name; those numbers cannot
be equated directly. Armada's `<2 2 3 4>` mapping is consistent with the Linux
driver and is also used by upstream WCD938x systems. Changing its fourth value
to `3` is not justified and is likely wrong.

The next low-risk lead was a control-numbering ambiguity. Linux's
SoundWire port controls are zero-based (`DMIC0` through `DMIC7`), but its DAPM
ADC widgets and mixer gates are one-based (`DMIC1` through `DMIC8`). The RP6
does expose `DMIC8_MIXER Switch`; the initial route matrix used DMIC6/7 port
controls and only DMIC6/7 mixer gates.

A supervised follow-up tested nine DMIC6/7 port and DMIC6/7/8 mixer
combinations. Every six-second direct capture produced the same deterministic
27,550/27,551-sample burst in the first second and zeros in all five later
seconds during the requested nearby-sound window. The mixer-numbering
hypothesis is therefore exhausted. Baseline controls and normal audio services
were restored and no sample was retained.

On 2026-10-16 a separately authorized, read-only root collector captured all
460 requested ASoC/DAPM and ALSA text files without recording audio or changing
controls. It confirms the WCD938x DMIC6/7/8 widgets, the TX macro's
`TX SWR_INPUT10`/SMIC/DEC0 widgets, and the static
`TX_AIF1 Capture -> TX_CODEC_DMA_TX_3 -> MultiMedia3 Capture` backend. The PCM
and backend graph exist rather than being absent wholesale. The capture was
taken after rollback, so conditional microphone routes were inactive. A
sanitized 149,369-byte archive is retained only under ignored `captures/`, and
the concise report was submitted as
[Armada issue #738](https://github.com/armada-os/armada/issues/738). The
submitted text is retained in `rp6-microphone-armada-issue-draft.md`.
Maintainer guidance is the next useful step, not another guessed mixer or boot
change.

The boot audit found that the active BLS entry uses `fdtdir`, the boot and
installed RP6 DTBs match, `/boot` is mounted read-only, and no live Device Tree
overlay interface is available. A separate BLS `devicetree` entry and GRUB
one-shot boot are plausible, but the protected effective GRUB configuration
was not verified. ABL can still select the untouched internal Android system,
but it is not a verified fallback between Armada entries. A bad DTB could thus
require external SD repair even though Android should remain unaffected.

The experimental PipeWire source and login route service were removed, the
verified mixer baseline was restored, and the immutable UCM file under `/usr`
was never changed. Exact evidence is in `rp6-microphone-2026-10-15.md`.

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

`scripts/armada/es-de-3.5-smart-collections.patch` extends that visibility
policy for ES-DE's existing `favorites` and `recent` automatic systems only.
It retains metadata-driven live membership and reduces `LAST_PLAYED_MAX` from
50 to 20. The local inspector mirrors those semantics without adding either
view to the manual manifest. On 2026-10-25 the patched artifact was rebuilt and
activated. The owner's subsequent manual publish enabled `favorites,recent`
without serializing either automatic view into the manual manifest.

`scripts/armada/es-de-3.5-collection-order.patch` corrects ES-DE's otherwise
alphabetical iteration of its custom-collection map. In collection-only mode,
the visible home order is Favorites, Last played, then the exact order stored
in `CollectionSystemsCustom` by the Collection Manager.

The patch is pinned to upstream ES-DE 3.5.0 commit
`50e4b600ae533d772bae3ff880d11a09b05dbe84` and is built as an ARM64 AppImage
inside a disposable Ubuntu 24.04 Podman container. This keeps build dependencies
out of Armada's immutable host image. The current artifact is installed at
`~/Applications/ES-DE-collections-only.AppImage` with SHA-256
`c96bdfe1fce351afd0ee331d4e592f1cced5586ef90dfa5f9ff08b1c5c145d9e`.
The official artifact remains at `~/Applications/ES-DE.AppImage` with SHA-256
`b6d34657842db89628d5bc42ed465b605108b45cb1d16b15332d6c9f60136a4b`.
Only `~/.local/share/applications/armada-es-de.desktop` selects between them;
`scripts/armada/activate-esde-collections-only.sh` performs a backed-up switch.

Custom membership files live under
`~/ES-DE/collections/custom-*.cfg`, and
`scripts/armada/configure-esde-collections.py` reproducibly creates 21
overlapping franchise and genre collections plus the Settings utility
collection. The last fully reconciled classification had 220 logical game
entries with 453 game memberships. Screen Mirroring and Bluetooth Headphones
now add two Settings utility entries/memberships. A 2026-10-25 read-only pass of
the current generator reported 223 logical entries and 456 memberships, but it
also found one pre-existing Platformer difference from the installed collection;
that unrelated collection was deliberately not rewritten during the Bluetooth
change. Support
tracks/descriptors behind PlayStation launch entries are not counted
separately. Counts are GTA Games 6, Zelda 5, Gargoyles Quest 3, Action 77,
Action RPG 41, Adventure 55, RPG 68, Tactical RPG 3, Strategy 9, Shooter 32,
Shoot 'em Up 16, Platformer 66, Beat 'em Up 7, Fighting 2, Racing 12, Sports 6,
Pinball 8, Puzzle 24, Rhythm 3, Simulation 6, Party & Casual 4, and Settings 2. The expanded
library's no-metadata scrape succeeded for 29 of 34 entries. Cave Story and
OpenTyrian were the only skipped logical games and use manual metadata plus
artwork extracted from their own PSP EBOOT files. Dustline, its Engine Lab,
and SNES Prince of Persia retain verified manual metadata. The media/rating
totals recorded before the latest PS3 and Settings additions remain a dated
snapshot rather than a statement about current completeness.

### Armada Miracast integration

GNOME Network Displays is installed as the Armada user's Flatpak rather than
in the immutable base image. It negotiated a working Wi-Fi Direct/Miracast
session with the owner's older Samsung TV on 2026-10-17. The owner verified the
mirrored picture, television audio, and automatic return to ES-DE.

The ES-DE `tools` source system contains a payload-free `.miracast` marker and
is exposed only through the custom Settings collection. Its command is
`toggle-miracast.sh`, which returns immediately to ES-DE after starting the
transient user unit `rp6-miracast.service`. `launch-miracast.sh` owns the
long-running Network Displays process, watches for its PipeWire/PulseAudio
sink, moves active streams and the default output to that sink, and restores
the prior non-Miracast sink when the connection or application ends. Once the
sink appears, `focus-esde-after-miracast.js` is loaded briefly through KWin's
session D-Bus API to raise the already resumed ES-DE window; it is then
unloaded. Selecting the same utility while the application/unit is active
stops both and returns audio to the built-in speaker.

The rejected first design ran Network Displays as a foreground ES-DE launch.
ES-DE consequently remained in its black launch state, and touching the device
could raise that surface over Network Displays and the mirrored output. Keep
the background toggle boundary: Network Displays manages the cast, while
ES-DE remains the interactive foreground.

`configure-esde-miracast.py` owns the custom system, Settings entry, metadata,
artwork, KDE launcher, wrappers, and KWin helper. Apply and rollback require
ES-DE to be closed. The verified post-fix rollback snapshot is
`esde-miracast-apply-20261017-180603+0300`.

### Armada Bluetooth-headphone integration

The 2026-10-25 live diagnosis showed that the paired JLab headset stayed
connected in A2DP while ES-DE and RetroArch both opened on the built-in speaker.
Neither launcher changed the route: PipeWire's configured global default was
still the speaker. Setting the Bluetooth sink as the real default and moving
both active streams immediately restored game audio, proving that this was a
routing-policy issue rather than a Bluetooth disconnect or profile switch.

The collection-only frontend now exposes a second Settings utility through a
dedicated internal `bluetooth` source system over the shared `~/ROMs/tools`
directory. `toggle-bluetooth-headphones.sh` starts or stops the collectible
`rp6-bluetooth-headphones.service`; `launch-bluetooth-headphones.sh` connects
the already-paired configured device, forces A2DP stereo, sets the PipeWire
default, moves existing streams, and retries after temporary loss. On a normal
stop it restores the prior non-Bluetooth sink and disconnects cleanly. The
manager yields to an active Miracast sink, while the toggle rejects changes
during an active `rp6-miracast.service` to avoid competing route owners.

The paired device address lives only in mode-0600
`~/.config/retroid-pocket/bluetooth-headphones.conf`; it is not embedded in
tracked scripts or documentation. `configure-esde-bluetooth.py` owns the
system entry, marker, metadata, artwork, KDE launcher, scripts, private config,
and collection-generator compatibility. Its known-good installation rollback
is `esde-bluetooth-apply-20261025-221405+0200`.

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
The logical-ROM scanner treats `.desktop` as the Steam launch extension. Their
collection memberships are explicit in the manual manifest and can overlap
with the same categories as ROMs. No storefront tile is exposed.

The user-scoped KDE autostart preflight no longer starts Steam. The earlier
`steam -silent` prewarm left its full library window resident behind the
frontend and consumed meaningful resources during mostly non-Steam use. At the
2026-10-16 change point, Steam's main process reported about 420 MiB RSS and its
nine web helpers about 1.06 GiB RSS; clean shutdown changed system used memory
from 3.6 to 2.7 GiB and available memory from 7.6 to 8.5 GiB.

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
When no Steam process exists, the wrapper starts Steam silently with that app
URI and waits up to 120 seconds for its client process. It remembers ownership
of that cold-started client and requests a clean `steam -shutdown` after the game
leaves the running list. If Steam was already running before the selection, the
wrapper leaves that user-owned session open.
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
`c96bdfe1fce351afd0ee331d4e592f1cced5586ef90dfa5f9ff08b1c5c145d9e`;
the immediately preceding artifact is in
`~/retroid-pocket-backups/esde-carousel-layout-preinstall-20261025-230440+0100`.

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
`~/ES-DE/themes/rp6-visual-grid-es-de` and overlays the selectable `rp6Grid`
fallback plus the active `rp6Stage` variant. Both retain the existing polished
black-and-gold collection home carousel and its custom gold Favorites and Last
played icons; `rp6Stage` overrides only the collection gamelist view. It uses a
matte-black wall, a distinct glossy floor, a large hard-edged screenshot frame,
and a raised seven-cover carousel. The carousel uses ES-DE's native live cover
reflections with low opacity and rapid falloff. A second flipped, vertically
faded screenshot/miximage provides a much quieter reflection behind the cover
row. Side covers are progressively smaller, desaturated, and dimmed while a
dynamic gold silhouette marks only the selected center cover. The silhouette
preserves the selected media's aspect ratio and shares its bottom floor anchor,
so short and square artwork stays attached without stretching. A small static
floor mask above the carousel attenuates only the otherwise dominant selected
reflection; side reflections retain their original strength.
The selected variant suppresses both the inherited help strip and its backing
panel, as well as the custom paging hint. Reclaiming that band lets the screen,
floor, and carousel shift down by `0.08` of the display; the cover baseline is
now `0.90`. A centered `marquee` image supplies title/logo art at the top. The
active theme deliberately defines no game-name text or fallback there.
`QuickSystemSelect` is set to `disabled` while the variant is active because
`GamelistBase` otherwise intercepts shoulder input before the carousel; B
remains the route back to the collection carousel. The carousel theme uses
public ES-DE elements; only the five-item Up/Down and shoulder jumps require
the source patch. The first device installation on 2026-10-26 is backed up at
`~/retroid-pocket-backups/esde-rp6-grid-20261026-175516+0200`; ES-DE parsed and
loaded the installed theme without errors or warnings. The dynamic-rim and
selected-reflection correction is backed up at
`~/retroid-pocket-backups/esde-rp6-grid-20261026-181315+0200` and also parsed
cleanly. The carousel then received a `-0.073` internal vertical offset so its
selected cover and reflection land on the rim's `0.82` floor line; the
pre-change backup is `esde-rp6-grid-20261026-181642+0200`. Owner visual
confirmation is still pending.
The cover silhouette is currently hidden for an isolated clean-layout
comparison; its definition remains in the theme. The pre-disable rollback is
`~/retroid-pocket-backups/esde-rp6-grid-20261026-181801+0200`.
The AppImage and theme before the marquee/fallback/downshift pass are preserved
as `esde-marquee-title-fallback-20261026-182927+0200` and
`esde-rp6-grid-20261026-182938+0200`. The rebuilt artifact and installed theme
loaded cleanly on 2026-10-26.
The initial fallback element used horizontal-container mode, which placed it in
ES-DE's separate container component list and bypassed the new ordinary-text
visibility hook. A plain-text correction then exposed a collection-wrapper
media-path mismatch: source marquee art could render while the wrapper still
reported no marquee, so the fallback stayed visible. The active theme removes
the fallback element entirely. The marquee maximum is `0.768 0.252`, 20 percent
below the preceding oversized pass. Preserve
`esde-rp6-grid-20261026-183318+0200` before the first correction and
`esde-rp6-grid-20261026-183629+0200` before the marquee-only correction. The
compiled fallback hook remains inert because no theme element opts into it.

The public Linux ES-DE source is MIT-licensed and can be forked. Its SDL input
manager contains mobile touch integration points, but the referenced Android
overlay implementation is not in the public repository, so the Linux build
cannot simply enable it. The observed FT5x06 touchscreen nevertheless delivers
correctly rotated 1920x1080 SDL finger coordinates and also generates synthetic
mouse events identified by `SDL_TOUCH_MOUSEID`.

The first experiment, `scripts/armada/es-de-3.5-gamelist-touch.patch`, added a
direct gesture layer that reached into the current gamelist and carousel. Its
AppImage had SHA-256
`58f75ec47774f4334743e7ab4bff36d4c929a16fe1a7ccb6a9e38b857e6834bd`.
On-device testing showed that it suppressed all normal frontend input, and the
process raised SIGBUS while being stopped. It was rejected and rolled back to
the known-good AppImage with SHA-256
`aa8ef983518ea3ec29b38af8a892a7b9609879a658fdc61d1b95a9de9957bb49` from
`~/retroid-pocket-backups/esde-gamelist-touch-pre-20261026-193233+0200.AppImage`.
That rejected implementation was replaced in the same tracked patch file; its
code is no longer present and must not be reconstructed or redeployed.

The safe replacement recognizes SDL finger down/motion/up events only while the
top-level GUI is a stationary collection gamelist. A gesture must begin in the
lower carousel band. The first verified version waited for release and then
enqueued ordinary mapped key events: one item initially, followed by a
distance-scaled one-to-eight-item version. A gesture of at most 500 ms and two
percent movement that starts and ends inside the center-cover hit area still
enqueues Enter through the normal `InputManager::parseEvent()` path. Linux
finger events are otherwise ignored by stock `InputManager`; SDL's
touch-generated mouse events also have no Linux mouse dispatch there.

The successor is applied by `build-esde-collections-only.sh`. Its initial
one-step AppImage, SHA-256
`096a430c642601378cc7b233b4dbe57d22c54d8330bb543e6759f85f1158c71b`, was
activated on 2026-10-26 after preserving the preceding artifact as
`~/retroid-pocket-backups/esde-gamelist-touch-successor-pre-20261026-235535+0200.AppImage`.
It loaded the full library and theme, retained the virtual Xbox controller, and
produced no startup error or coredump. The owner then verified touch operation;
the log records a clean touch-launched game and return to ES-DE.

The active 2026-10-27 follow-up scales the completed swipe from one to eight
items based on distance. Its SHA-256 is
`d5cb8ed33108a30f4778c13534ae8f587db4b25d2933e4bd84b249c8373e810b`.
The verified single-step binary is preserved at
`~/retroid-pocket-backups/esde-gamelist-touch-single-step-pre-20261027-000915+0200.AppImage`,
and its patch at
`~/retroid-pocket-backups/esde-gamelist-touch-single-step-20261027-000315+0200.patch`.
The distance-scaled build loaded cleanly in 3.348 seconds with the virtual Xbox
controller and no coredump. The owner found its release-only response
disconnected despite the correct proportional result. It is preserved at
`~/retroid-pocket-backups/esde-gamelist-touch-release-distance-pre-20261027-002850+0200.AppImage`;
its patch is preserved at
`~/retroid-pocket-backups/es-de-3.5-gamelist-touch-release-distance-20261027-002231+0200.patch`.

The active successor adds a narrow touch API from `ViewController` through the
current `GamelistView`/`PrimaryComponent` to a horizontal gamelist carousel.
After 1.2 percent horizontal movement wins the direction lock, carousel camera
offset tracks the finger continuously using the theme's real item spacing.
Crossing a cover center updates the cursor, title media, and navigation sound
without starting the ordinary cursor animation. Release projects the recent
velocity by 180 ms, adds at most three momentum items, caps total travel at
eight, and uses the existing carousel animation to snap to the final cover. A
pause longer than 120 ms before release removes stale momentum. Keyboard,
controller-button, device, quit, or meaningful controller-axis input first
snaps/cancels the live drag, then continues through normal InputManager dispatch;
minor axis jitter is ignored. The final AppImage SHA-256 is
`5b739aacf1566081c206e5b173f727519aeb49180358b98769a2cb9e7a16c29f`.
It loaded the full library and theme in 5.501 seconds, detected the virtual Xbox
controller, and produced no warning, error, or new coredump. The owner verified
the direct-drag feel on 2026-10-27. The first direct-drag artifact is retained at
`~/retroid-pocket-backups/esde-gamelist-touch-direct-drag-initial-pre-20261027-003606+0200.AppImage`.

The active follow-up generalizes that same horizontal direct-drag API to
`SystemView` and the centered collection-home carousel. Home drags use the same
direction lock, theme-derived spacing, live selection changes, release momentum,
eight-item cap, and snap behavior; a stationary tap on the centered collection
opens it. The game-browser behavior is unchanged. The deployed AppImage SHA-256
is `c96bdfe1fce351afd0ee331d4e592f1cced5586ef90dfa5f9ff08b1c5c145d9e`, and
the tracked touch patch SHA-256 is
`c0c58ce859645c153c2720469f77ccee069f704f664d1ce46d3dc37680c8d40f`.
The preceding game-only patch is preserved at
`~/retroid-pocket-backups/es-de-3.5-carousel-touch-game-only-20261027-004809+0200.patch`.
The preceding AppImage and settings are preserved as
`esde-carousel-home-button-swap-pre-20261027-005342+0200.AppImage` and
`esde-carousel-home-button-swap-pre-20261027-005342+0200-es_settings.xml`.
Enabling ES-DE's built-in `InputSwapButtons` setting made all physical controls
unresponsive in the owner's first test. It was restored to `false`, the same
touch-enabled AppImage was retained, and the frontend was restarted. Do not use
that global setting again for the RP6 A/B correction; it also swaps X/Y, and a
narrower standard ES-DE controller configuration was installed instead. The
complete map at `~/ES-DE/settings/es_input.xml` targets only the virtual Xbox
GUID `0300f5a35e040000120b000001000000`, retains every default control, and
exchanges only A/B button IDs. `InputSwapButtons` remains false, so X/Y and all
non-face controls are untouched. Its tracked source is
`scripts/armada/es-de-rp6-input.xml`, SHA-256
`fc95d460a459824d91ce501062765309c86aca47d5720831bf11f18d0752d792`.
Removing or moving that device-local file restores default mapping. ES-DE
started with the custom map; the owner verified touch navigation and the intended
physical A-confirm/B-cancel mapping on 2026-10-27. A deliberate
generated-service stop during
validation reproduced its existing five-second TERM timeout and systemd SIGABRT
fallback, creating wrapper and `es-de` coredumps at 00:55. The subsequent start
remained active; those forced-stop dumps are not evidence of a spontaneous
touch-path failure.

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
