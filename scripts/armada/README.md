# Armada change helpers

These scripts are for the inspected Retroid Pocket 6 Armada installation.
They must not be applied to another device without checking its services and
paths first.

## Direct USB file transfer

`rp6-usb-transfer.sh` creates a runtime-only USB NCM network between Armada and
a directly connected Windows 10/11 PC:

```text
bash ./rp6-usb-transfer.sh status
sudo bash ./rp6-usb-transfer.sh enable
sudo bash ./rp6-usb-transfer.sh restart
sudo bash ./rp6-usb-transfer.sh disable
```

Armada uses the fixed link-local address `169.254.77.1/16`. Windows should
self-assign its side after enumerating the native NCM adapter; files can then be
copied with the existing key-based SSH/SFTP setup using `armada@169.254.77.1`.
The script does not enable forwarding or share Armada's Wi-Fi connection.

This path was verified on 2026-10-14: Windows loaded its built-in `UsbNcm Host
Device` driver, SSH connected over the cable, and an SCP test matched SHA-256
at both ends. With this workspace's existing `pocket6-linux` SSH alias, force
only the destination address to keep using its saved user and key settings:

```text
scp -o HostName=169.254.77.1 "C:\path\to\file" pocket6-linux:~/
scp -o HostName=169.254.77.1 pocket6-linux:~/path/to/file .
```

For a GUI, use an SFTP client with host `169.254.77.1`, user `armada`, and the
same private key used by the saved SSH connection. This is USB networking plus
SFTP, not Android-style MTP, so Windows does not show Armada as a drive.

The gadget is not persistent and disappears on reboot. `disable` removes only
the exact `rp6-transfer` ConfigFS gadget, its runtime address, and its transient
firewall assignment. It refuses to displace a different active USB gadget and
rolls back its own partially created gadget if enabling fails.

For controller/touch use on the device, copy `rp6-usb-transfer.desktop` to the
Armada desktop and keep `rp6-usb-transfer-launcher.sh` beside the helper under
`~/retroid-pocket-tools`. The **Enable or Restart USB Cable Transfer** icon
opens the normal graphical administrator-password prompt, enables the
runtime-only gadget when absent, restarts it when already active, and reports
the result in a dialog.

`sync-roms-over-usb.ps1` is the Windows-side content-aware ROM synchronizer.
It hashes both trees, reuses identical files even when an earlier test used a
temporary name, transfers only missing data over SFTP, commits uploads with an
atomic temporary-name/rename sequence, and verifies every destination SHA-256.
The historical full-tree invocation was:

```text
powershell -File .\sync-roms-over-usb.ps1 -SourceRoot ..\..\ROMs
```

It records the staging workflow used in the 2026-10-15 reconciliation. The
canonical collection has since moved to
`D:\ROMS`, while Armada is now explicitly a curated subset. Do not point the
synchronizer at `D:\ROMS` merely because it is canonical: the script attempts
to place every file under the supplied source root on Armada. Use an intentional
deployment staging tree or a specifically selected platform subtree. The script
does not decide collection membership and must not be used as a bidirectional
mirror or as authority to delete canonical files.

If an older, non-atomic run was interrupted after creating a partial final
path, resume that known transfer with `-RecoverInterruptedTransfer`. Conflicts
and temporary fragments are moved under `~/retroid-pocket-backups` rather than
deleted. Routine output deliberately omits ROM filenames except for the
explicit Vice City naming check.

## Desktop boot policy

`desktop-session-policy.sh` manages only the local policy layered over
`armada-session-default.service`:

```text
sudo ./desktop-session-policy.sh status
sudo ./desktop-session-policy.sh desktop
sudo ./desktop-session-policy.sh last-selected
sudo ./desktop-session-policy.sh gaming
```

- `desktop` keeps Armada's boot-time policy service enabled but overrides its
  command so KDE Plasma is selected on every boot.
- `last-selected` disables the reset service so the most recently selected
  SDDM session persists.
- `gaming` removes this workspace's override, re-enables the service, and
  restores Armada's original Steam Gaming Mode default.

The script does not restart SDDM or reboot the device. This avoids terminating
the active desktop unexpectedly; verify the result on the next normal reboot.

## ES-DE after desktop login

`es-de-desktop-autostart.sh` keeps the desktop-first boot policy and adds ES-DE
as a normal KDE autostart application:

```text
bash ./es-de-desktop-autostart.sh status
bash ./es-de-desktop-autostart.sh enable
bash ./es-de-desktop-autostart.sh disable
```

The managed autostart entry runs
`~/retroid-pocket-tools/es-de-desktop-autostart-launch.sh`. On the Pocket 6 it
asks InputPlumber for Armada's supported `xbox-series` target, waits for the
virtual `js1`, and only then launches the AppImage selected by
`~/.local/share/applications/armada-es-de.desktop`. The backed-up launcher
switch between the custom and official AppImages therefore remains the single
source of truth. This user-scoped preflight does not change
`/etc/armada/controller.conf` or Armada's Gaming Mode default. If the virtual
controller does not appear, it leaves KDE available instead of starting an
uncontrollable frontend. KDE continues running behind ES-DE, so a normal ES-DE
exit reveals the desktop. `disable` removes only the exact managed entry (or
the earlier managed symlink) and refuses to remove an unrelated entry.

The preflight intentionally does not start Steam. Steam is now on-demand because
the resident client and web helpers cost meaningful memory even when most of the
session is spent in emulators or non-Steam games.

## Miracast screen mirroring

The user-scoped GNOME Network Displays Flatpak provides the verified wireless
display path for the owner's Miracast-only Samsung TV. Install the tracked
helpers under `~/retroid-pocket-tools`, close ES-DE, and manage the integration
with:

```text
flatpak install --user flathub org.gnome.NetworkDisplays
python3 ./configure-esde-miracast.py status
python3 ./configure-esde-miracast.py apply
python3 ./configure-esde-miracast.py rollback ~/retroid-pocket-backups/esde-miracast-apply-TIMESTAMP
```

`apply` requires `org.gnome.NetworkDisplays` to be installed for the current
user. It adds a payload-free `tools` system, one Settings collection entry,
manual metadata/artwork, and a matching KDE launcher. It backs up every managed
path first and refuses to edit ES-DE while ES-DE is running.

`toggle-miracast.sh` is the frontend command. The first selection starts
`launch-miracast.sh` in the collectible user unit `rp6-miracast.service` and
returns immediately, allowing ES-DE to resume. The manager follows the
connection-created audio sink, routes the default and current streams to the
TV, and briefly loads `focus-esde-after-miracast.js` so KWin raises ES-DE after
the TV connects. Selecting Screen Mirroring again kills only Network Displays,
stops the transient unit, and restores the prior non-Miracast sink. Closing the
application has the same audio-restoration behavior.

Do not change this back to a foreground ES-DE command. That tested design left
ES-DE on its black launch surface and allowed a touch to raise the black surface
over both the local and mirrored displays. The background toggle was owner-
verified for picture, TV audio, and automatic ES-DE return on 2026-10-17. The
known-good rollback is
`~/retroid-pocket-backups/esde-miracast-apply-20261017-180603+0300`.

## Bluetooth headphones

`configure-esde-bluetooth.py` adds a separate Bluetooth Headphones source
system whose only payload is a `.bluetooth` marker exposed through the existing
Settings collection. It discovers one connected paired audio device at apply
time (or accepts its exact alias through `--device-name`) and writes the device
address only to an owner-readable file on Armada; the address is not tracked in
this repository.

```text
python3 ./configure-esde-bluetooth.py status
python3 ./configure-esde-bluetooth.py apply
python3 ./configure-esde-bluetooth.py rollback ~/retroid-pocket-backups/esde-bluetooth-apply-TIMESTAMP
```

Selecting Bluetooth Headphones starts the collectible transient unit
`rp6-bluetooth-headphones.service` and returns immediately to ES-DE. Its manager
powers on Bluetooth, connects the already-paired device, selects A2DP stereo,
makes that sink the real PipeWire default, and moves existing streams. It then
reconnects and reapplies the route after temporary device loss. Selecting the
entry again stops the manager, disconnects the headset, and restores the prior
non-Bluetooth sink. It yields while the Miracast manager is active; the toggle
refuses a route change until Screen Mirroring is stopped.

Apply and rollback require ES-DE to be closed and back up every managed path.
The manual collection manifest currently places both `.bluetooth` and
`.miracast` utilities in Settings. The first live installation is backed up under
`~/retroid-pocket-backups/esde-bluetooth-apply-20261025-221405+0200`.

The stock Steam system launches in the background, allowing ES-DE to accept a
second game while Steam is still preparing the first. `launch-steam-game.sh`
instead holds an exclusive per-user lock, submits the desktop launcher's app ID,
and follows Steam's tracked-process log until the game leaves its running list.
If Steam is not already running, the guard starts it silently with the selected
app URI and waits up to 120 seconds for the client process. A client started by
the guard receives a normal `steam -shutdown` request after the game exits; a
Steam session that was already running is left alone.
`configure-esde-steam-launch-guard.py` reversibly installs a custom foreground
Steam system definition:

```text
python3 ./configure-esde-steam-launch-guard.py status
python3 ./configure-esde-steam-launch-guard.py apply
python3 ./configure-esde-steam-launch-guard.py rollback ~/retroid-pocket-backups/esde-steam-launch-guard-TIMESTAMP
```

Run `apply` or `rollback` only while ES-DE is closed. This changes neither the
imported desktop shortcuts nor Steam's game files.

`force-steam-game-fullscreen.js` is loaded dynamically by the guard for one
launch only. It uses KWin's `windowAdded` event and matches only the
`steam_app_*` resource class. The rule activates that game window, removes its
border, sizes it to the output geometry, and keeps it above Plasma's panel.
Steam UI, dialogs, ES-DE, and Plasma are not matched. The wrapper unloads the
script on every exit path, so it does not establish a persistent desktop-wide
window rule.

## Pocket 6 microphone prototype

Status: failed and rolled back. The original Odin 2 route failed, and the
Pocket 6 mixer-only route produces only a fixed startup transient followed by
zeros. This was reproduced through direct ALSA, PipeWire, and Firefox. The
user-level source and login service are not installed.

```text
bash ./rp6-microphone-prototype.sh status
bash ./rp6-microphone-prototype.sh remove BACKUP_DIR
```

`BACKUP_DIR` must contain an `alsa-state` captured before the route was first
changed. `remove` disables the service, removes only the managed PipeWire
fragment, and restores the exact verified baseline controls. `install` now
refuses by default because exposing a source is not proof of sustained capture.

The capture-test commands require explicit
`RP6_MIC_CAPTURE_APPROVED=1`. They write only to `/dev/shm`, print numeric
signal statistics, and delete the sample. Never use them without the owner's
approval. They now inspect the final second as well as whole-capture levels.
See `rp6-microphone-2026-10-15.md` for the measured failure, rollback, and the
follow-up audit that rejected the suspected device-tree mapping change.
`matrix-test` also tested nine plausible DMIC6/7 port and DMIC6/7/8 DAPM-gate
combinations; all produced the identical startup transient and then zeros.

`collect-rp6-dapm.sh` is a read-only, root-gated follow-up collector. It reads
only ASoC/DAPM text diagnostics plus the ALSA inventory, records no audio, and
writes a user-owned snapshot below `~/retroid-pocket-backups`. Run it locally
in Armada's Konsole so the administrator password remains private:

```text
sudo ~/retroid-pocket-tools/collect-rp6-dapm.sh
```

For the Pocket 6 virtual keyboard, `collect-rp6-dapm-launcher.sh` and
`collect-rp6-dapm.desktop` provide the same operation through a graphical
administrator prompt. The launcher neither receives nor stores the password.

`rp6-microphone-browser-test.html` is the local-only Firefox diagnostic used
during the trial. Serve it only from `127.0.0.1`; it neither uploads nor saves
audio. It confirmed that Firefox could open an uncorked stream from the
prototype source, but that stream still became silent after the startup
transient.

## ES-DE and PS2 trial

On December 21, 2026 ARMSX2 3.0.4 was set to ignore double taps for
fullscreen switching. The global `[UI]` entry in
`~/.config/ARMSX2/inis/PCSX2.ini` is `DoubleClickTogglesFullscreen = false`.
The configurator retains this choice. StartFullscreen, Alt+Enter and the
controller exit chord are unchanged. The isolated `-testconfig` check passed
with the session's Wayland display. Physical touch was not tested.
To undo, close ARMSX2 and change only that entry to true. The prior INI and
configurator are under `~/retroid-pocket-backups/armsx2-doubletap-20261221`.

`install-emulation-trial.sh` installs pinned official ARM64 releases in the
user's home without changing the bootc image:

- ES-DE 3.5.0 from the official ES-DE GitLab package;
- ARMSX2 3.0.4 for Linux ARM64 from the official ARMSX2 GitHub
  release, verified against its published SHA-256 digest;
- Armada's ES-DE mappings pinned to the inspected upstream commit;
- desktop entries and an empty `~/ROMs/ps2` directory.

It does not copy ROMs, BIOS files, saves, or Steam shortcuts. The current
workspace script preserves existing ES-DE mapping files and the selected
ES-DE desktop entry. It still replaces both destination AppImages and the
ARMSX2 desktop entry. Check those paths before a rerun. Older copies also
replace ES-DE mappings and the desktop entry, including custom selections.

`configure-armsx2-trial.sh` configures ARMSX2 after its `-testconfig` mode has
created `~/.config/ARMSX2` and an owner-provided, validated 4 MiB BIOS has been
placed at `~/.config/ARMSX2/bios/ps2-bios.bin`. The BIOS is deliberately not
included in this repository or script. It backs up `PCSX2.ini`, maps the
InputPlumber virtual Xbox pad as a DualShock 2, enables fullscreen/fast boot,
and installs `~/.local/bin/armsx2` so ES-DE launches the AppImage in batch mode.

- Select+X opens ARMSX2's pause menu;
- Select+Start exits back to ES-DE;
- Select+R1 saves and Select+L1 loads the current state slot.

`configure-rpcs3-terraria-trial.sh` manages the separate native ARM64 RPCS3
test. It verifies pinned checksums for the official AppImage, firmware package,
and private image; installs firmware into the AppImage's portable home;
and writes the Pocket 6 SDL controller profile. The live RPCS3 device key is
`Xbox Series X Controller 1`, and face buttons must use RPCS3's positional
`West`/`South`/`East`/`North` names rather than Xbox letters. The PS button is
available through Home/Guide or Select+Start.

```text
bash ./configure-rpcs3-terraria-trial.sh status
bash ./configure-rpcs3-terraria-trial.sh install-firmware
bash ./configure-rpcs3-terraria-trial.sh configure-controller
bash ./configure-rpcs3-terraria-trial.sh launch
```

`configure-esde-rpcs3.py` promotes the proven trial into the frontend. It moves
the verified image to `~/ROMs/ps3/Terraria.iso`, installs a PS3 custom-system
entry, metadata and artwork, and uses `launch-rpcs3-game.sh` as a foreground
process. When RPCS3 exits through its PS menu, ES-DE resumes. Before applying,
the helper backs up every gamelist plus the custom systems file and affected
media/wrapper; it never copies the private image into a backup or this repo.
Refresh the local inspector afterward, assign Terraria to the desired
collections, and publish the manual draft:

```text
python3 ./configure-esde-rpcs3.py status
python3 ./configure-esde-rpcs3.py apply
python3 ./configure-esde-rpcs3.py rollback ~/retroid-pocket-backups/esde-rpcs3-TIMESTAMP
```

The owner verified frontend launch, in-game controls, clean exit, and return to
ES-DE on 2026-10-16. A visible ES-DE window is not proof that startup is ready:
the first post-integration cold start took 212.299 seconds and accepted no input
until controller setup and theme loading completed in `es_log.txt`.

`configure-esde-rpcs3-skyrim.py` adds Skyrim BLUS30778 to that proven base. It
requires the checksum-pinned image in the RPCS3 trial directory, moves it into
`~/ROMs/ps3`, merges metadata without discarding existing PS3 play statistics,
installs artwork, and creates the official title-specific `Write Color Buffers`
override together with the Pocket 6-validated `OpenGL` renderer and `Async
Recompiler (multi-threaded)` shader mode. It backs up every gamelist, PS3 media,
and any prior title config but never copies the ISO into a backup:

```text
python3 ./configure-esde-rpcs3-skyrim.py status
python3 ./configure-esde-rpcs3-skyrim.py apply
python3 ./configure-esde-rpcs3-skyrim.py rollback ~/retroid-pocket-backups/esde-rpcs3-skyrim-TIMESTAMP
```

The initial v1.00 boot compiled successfully but then stalled before any RSX
submission. Sony's cumulative v1.09 update is now installed separately in the
portable RPCS3 home at `dev_hdd0/game/BLUS30778`. Its PARAM.SFO identifies
BLUS30778 version 01.09. Delete only that title directory to roll back the update
while preserving the ISO, firmware, global configuration, and other games.
The first updated boot completed its new cache build but then reproduced the
same six-SPU saturation and no-render stall as v1.00, so the update alone is not
a fix.

OpenGL renders Skyrim correctly on the Pocket 6 but does not cover KDE's panel
under native Wayland. An early KWin resize helper was rejected after a loading
stall and geometry mismatch. `launch-rpcs3-game.sh` instead selects Qt/XCB only
for the canonical OpenGL images `~/ROMs/ps3/Skyrim.iso` and
`~/ROMs/ps3/Dark Souls II.iso`, allowing KWin to honor RPCS3's own
`--fullscreen` hint. RPCS3 games not on that allowlist remain on native Wayland. Skyrim's active
title config also selects `Async Recompiler (multi-threaded)`: freedreno lacks
the bindless-texture feature required by RPCS3's default shader-interpreter path,
which caused repeated compilation failures and an RSX worker segfault. The
non-interpreter setting played through the full intro, generated 502 OpenGL
pipelines, and exited cleanly to ES-DE. A warm launch reused that cache, played
smoothly, expanded it to 621 pipelines for newly visited scenes, and again
exited cleanly without a renderer failure. Preserve the active cache. Temporary
fallback output can still appear while a genuinely new shader compiles, and the
owner reports subtle white speckles in dark areas. Earlier MSAA Disabled and
Write Depth Buffer failures were Vulkan-only and do not rule out isolated tests
against the current OpenGL/non-interpreter baseline.

`configure-esde-rpcs3-darksouls2.py` adds the checksum-pinned BLUS41045 image
after it has already been placed at `~/ROMs/ps3/Dark Souls II.iso`. It merges
manual metadata, installs staged public artwork, and creates an isolated first-
test config with OpenGL and `Async Recompiler (multi-threaded)`. It intentionally
does not copy Skyrim's `Write Color Buffers` override. Every gamelist, the PS3
media tree, and any prior BLUS41045 config are backed up before application:

```text
python3 ./configure-esde-rpcs3-darksouls2.py status
python3 ./configure-esde-rpcs3-darksouls2.py apply
python3 ./configure-esde-rpcs3-darksouls2.py rollback ~/retroid-pocket-backups/esde-rpcs3-darksouls2-TIMESTAMP
```

`launch-vita3k-game.sh` launches an already installed Vita title by title ID.
It validates the Pocket 6 and title installation, prevents concurrent launches,
forces the working Qt/XCB frontend, and keeps Vita3K in the foreground for a
future ES-DE integration. The SDL frontend is intentionally excluded because
build 4187 crashes on Wayland Vulkan surface creation and stalls when forced to
X11 on the current Armada session. `vita3k-vitasnake.desktop` supplies the
one-click KDE trial shortcut for the installed `GRZB00002` homebrew test.
`vita3k-controller-exit.py` monitors the virtual Xbox controller and, on
Select+Start, loads the one-shot `close-vita3k-window.js` KWin helper. That
helper sends a normal close request only to Vita3K's Qt main window; the
launcher stops the guard and unloads the helper when the emulator exits. The
native desktop-only exit confirmation is disabled for this console-style path.
`dismiss-vita3k-update-window.js` is a narrowly targeted one-shot helper for
closing Vita3K's controller-inaccessible `Update Available` notice while a
pinned build is under test.

`install-retroarch-trial.sh` installs the current Flathub ARM64 RetroArch into
the user's Flatpak installation, grants access to the Armada home/removable
media, supplies Armada's missing Linux ARM64 core-updater URL, and installs the
verified Gambatte, Mesen, Snes9x, Genesis Plus GX, mGBA, ParaLLEl N64, Beetle
PSX, and PPSSPP cores required by ES-DE's default mappings for the staged
systems. It also installs Beetle PSX HW, Mesen 2 and bsnes. Fresh profiles
get the tested hardware renderer, PSP and HD Mode 7 defaults. Restoring
the [ES-DE choices and game profiles](../../emulator-profiles-2026-12-21.md)
and copying current PS1 memory cards are separate steps. The installer
also applies the tested Pocket 6 fullscreen and InputPlumber
controller settings. Without an owner-provided PlayStation BIOS, Beetle PSX
uses OpenBIOS, which may have lower compatibility than verified original
firmware. PPSSPP needs no BIOS, but it does require helper assets; the script
installs Libretro's verified `PPSSPP.zip` system-file package.
The December 20 core pins require Skip BIOS enabled with the built-in
OpenBIOS on the tested RP6. The installer initializes this for new profiles.
For existing Beetle profiles on a system without recognized PS1 firmware,
the installer stops before making changes if Skip BIOS is missing or off.
Close RetroArch, back up the named options file and enable the indicated
key for OpenBIOS. Check any per-game overrides separately. A recognized
external firmware filename alone cannot establish compatibility across
regions. See [the migration record](../../emulator-update-2026-12-21.md).

When a core inherits settings from the RetroArch global options file, the
installer leaves those settings in place. Check the effective resolution
in Core Options after restoring an older profile. These trial installers
can also change controller settings and global RetroArch hotkeys.
The targeted update did not run them.

The installer accepts absolute and `~/` profile paths. A relative path
depends on the frontend's working directory, so the preflight stops
instead of guessing. Use an unambiguous path to the same options file.
New Beetle boot defaults are written before installing replacement cores.
PPSSPP stages both core and assets before switching. If the original
asset backup already exists and new assets are needed, verify and archive
that backup separately before retrying. A failed core rename rolls back
the asset swap. Close RetroArch before installation and keep a separate
checkpoint for power loss or a forced stop.

Run `bash scripts/armada/test-emulator-profiles.sh` from the PC workspace
with Git Bash for the offline profile checks. The optional argument is the
parent of the private `emu-update-20261221` and `emu-enhance-20261221`
directories. The test uses a temporary home, serves pinned core and asset
archives from those folders, and simulates Flatpak. It checks initial
settings, repeat installs, OpenBIOS preflight, inherited options, preservation
of a save marker and the ES-DE mapping and launcher setup. It does not launch
a game or contact the device.

- RetroArch udev pad index 0 (the usable virtual Xbox controller);
- both the D-pad and left analogue stick provide directional input;
- Select+X for the RetroArch menu;
- Select+Start to exit back to ES-DE.

The core downloads use Libretro's changing `latest` URL but fail closed unless
each extracted ARM64 binary matches its pinned December 20, 2026 build. The
PPSSPP system-file archive is pinned the same way and its required data-ROM
checksum is checked. Revalidate and update digests deliberately when upgrading.
Before the first
configuration change, the script preserves
`retroarch.cfg.before-rp6-frontend-trial`; an existing different core is
likewise backed up before replacement. It otherwise leaves RetroArch user data
in place.

PPSSPP is given a core-specific Vulkan override after its first OpenGL launch
rendered only black on the Pocket 6 Wayland/Adreno desktop. The script preserves
pre-change PPSSPP option/override files with the suffix
`.before-rp6-vulkan-trial`. Beetle PSX HW also has a Vulkan override.
The global RetroArch video driver remains unchanged.

### 2026-10-16 PS2 Spider-Man batch

`import-ps2-spider-man-batch.py` manages the verified metadata and media for
the two PS2 additions imported on 2026-10-16. Stage the tracked set of covers,
screenshots, and clear logos under
`~/retroid-pocket-tools/ps2-spider-man-media`, exit ES-DE, and run:

```text
python3 ./import-ps2-spider-man-batch.py status
python3 ./import-ps2-spider-man-batch.py apply
python3 ./import-ps2-spider-man-batch.py rollback ~/retroid-pocket-backups/esde-ps2-spider-man-TIMESTAMP
```

`apply` requires both validated disc images, backs up the PS2 gamelist and all
affected media destinations, writes the gamelist atomically, and protects the
manual records from future multi-scrapes. It does not manage or copy ROMs.
Disc identity and USA release metadata were checked against the internal
`SYSTEM.CNF` records and the GameFAQs release pages. Covers and gameplay images
come from Libretro's PlayStation 2 thumbnail archive; clear logos come from the
LaunchBox Games Database. The downloaded media is staged locally and on Armada,
not committed to this repository.

## Custom ES-DE collections

Collection membership is manual and is owned by the tracked
`esde-collections.json` manifest. The Windows Library Inspector is the normal
editor: **Manage collections** changes and previews a local draft, while the
separate **Publish to Armada** action backs up and installs that draft. No title
or scraped-genre classification rules remain.

`configure-esde-collections.py` is the device-side validator, apply helper, and
rollback path. Install it together with `esde-collections.json`, then run it as
the normal Armada user while ES-DE is closed:

Exit ES-DE through its own UI before applying changes. A managed-service stop
of the custom build on 2026-10-15 ended in a coredump, although the subsequent
restart was healthy and no configuration or library data was lost.

```text
python3 ./configure-esde-collections.py status
python3 ./configure-esde-collections.py apply
python3 ./configure-esde-collections.py rollback ~/retroid-pocket-backups/esde-collections-TIMESTAMP
```

Collections can overlap freely, but every membership is explicit. The manifest
stores opaque SHA-256 keys derived from normalized logical paths, not private
filenames. The local snapshot resolves those keys to titles for editing; the
device helper resolves them to existing launchable paths during validation and
apply. PlayStation playlists remain one logical entry and referenced BIN/CUE
support files are not separately exposed.

`apply` first backs up the existing ES-DE settings and collections under
`~/retroid-pocket-backups`. With the custom frontend build it enables the flat,
collection-only home view, sorts favorites first and names ascending within
both favorite states, writes exactly the ordered custom collections in the
manifest, and removes custom collection files that are no longer in the draft.
It does not alter scraper preferences, launch ES-DE, or start scraping.

### Installed Steam games

`inspect-installed-steam.py` inventories only local Steam installation
manifests and Steam-generated desktop launchers; it does not inspect account
data or the uninstalled cloud library. `import-steam-esde.py` then imports
eligible installed games as launcher entries while Steam retains ownership of
all game files:

```text
python3 ./inspect-installed-steam.py
python3 ./import-steam-esde.py plan
python3 ./import-steam-esde.py status
python3 ./import-steam-esde.py import --appid 107100
python3 ./import-steam-esde.py import --all
python3 ./import-steam-esde.py rollback ~/retroid-pocket-backups/esde-steam-import-TIMESTAMP
```

Run `plan` and `status` read-only. Run `import` or `rollback` only while ES-DE
is closed. Each import first backs up `~/ROMs/steam`, the Steam gamelist, and
Steam media. The helper copies existing `.desktop` launchers, retrieves English
public Steam Store metadata and gameplay screenshots, and prefers Steam's local
600x900 cached cover. It preserves ES-DE favorite and play-history fields on
reruns. GRID (2008), whose Store API record is no longer available, has an
explicit audited fallback. After importing, refresh the local inspector, assign
the new title manually, and publish the collection draft before restarting
ES-DE.

`es-de-3.5-collections-only.patch`, `es-de-3.5-grid-paging.patch`,
`es-de-3.5-grid-row-navigation.patch`, `es-de-3.5-carousel-five-jump.patch`,
`es-de-3.5-global-search.patch`, and
`es-de-3.5-global-search-menu-scale-fix.patch`, plus
`es-de-3.5-smart-collections.patch`, `es-de-3.5-collection-order.patch`, and
`es-de-3.5-marquee-title-fallback.patch`, together with
`build-esde-collections-only.sh` provide
the owner-specific flat home view that stock ES-DE does not support. The patch
adds an opt-in `CollectionOnlySystemView` setting. When enabled, original game
systems remain loaded for launching, scraping, metadata and collection editing,
but only discrete custom collections are shown in the home carousel and quick
system navigation. If no custom collection is available, it safely falls back
to the normal system view.

The smart-collections patch admits only ES-DE's built-in **Favorites** and
**Last played** automatic collections into collection-only mode and changes the
upstream last-played cap from 50 to 20. Their memberships remain live ES-DE
metadata views rather than custom collection files. Applying or publishing the
manual manifest enables `favorites,recent`; it does not serialize either smart
collection into `esde-collections.json`.

The build helper pins ES-DE 3.5.0 by commit, applies the patches, and creates an
ARM64 AppImage inside a disposable Ubuntu 24.04 Podman container. Build tools
and development packages do not modify Armada's immutable host image. The
official AppImage must be retained as the rollback copy when deploying the
custom artifact.

The grid-paging patch adds controller page movement to grid views. Left/right
shoulder advances or rewinds by `columns * visible rows`; the older RP6 5x2
variant therefore moves exactly 10 games. Ordinary directional input is
unchanged.

The row-navigation patch makes grid viewport movement edge-based. D-pad or
analogue Up/Down first traverses the rows already visible; the viewport scrolls
only when the cursor would move beyond its upper or lower edge. This avoids an
immediate reverse scroll after navigating downward in a two-row grid.

The carousel patch retains one-item Left/Right movement in a horizontal game
carousel and maps Up/Down plus L1/R1 to five-item jumps. The current RP6 theme
uses this carousel; the grid patches remain in the build for compatibility with
the older grid variant.

The touch patch is deliberately limited to the horizontal collection-home and
collection-gamelist carousels. After a small direction lock, a drag beginning
over the visible row moves it continuously at its theme-defined item spacing and
changes selection as each item crosses center. Release applies a short velocity
projection and snaps with ES-DE's ordinary carousel animation; total travel is
capped at eight items, and holding still before release suppresses momentum. A
short tap must begin and end on the highlighted center collection or cover to
use the same selection path as the A button. Screenshot media and menus are not
touch targets. Gestures are ignored during view transitions. Existing
keyboard/controller dispatch remains on `InputManager`; meaningful physical
input cancels a live drag before it is dispatched, while minor axis jitter does
not. The center tap alone is translated to an Enter key event.

The global-search patch maps R3 to a session-only title filter while preserving
L3 random selection. It normalizes case, punctuation, and accents, requires all
query tokens in any order, applies alongside normal per-collection filters, and
hides collections without a hit from the carousel. An open collection may stay
visible with zero results until B returns; it never redirects to a different
collection. A global miss shows a dedicated R3-to-change-or-clear screen.

The menu-scale follow-up delays construction of search overlay text until after
the display is initialized. This prevents ES-DE's cached standard font sizes
from being initialized at the three-pixel minimum. It also lets search rebuild
the filtered views without reloading themes or navigation sounds.

After the custom build has been tested, `activate-esde-collections-only.sh`
switches only the user desktop entry between the custom and official AppImages:

```text
bash ./activate-esde-collections-only.sh status
bash ./activate-esde-collections-only.sh activate
bash ./activate-esde-collections-only.sh official
bash ./activate-esde-collections-only.sh rollback ~/retroid-pocket-backups/esde-launcher-TIMESTAMP
```

Every switch first backs up the current desktop entry. Neither AppImage is
deleted, so returning to the official frontend does not require rebuilding or
redownloading anything.

### Targeted metadata retry

`prepare-esde-metadata-retry.py` prepares clean metadata search names for the
10 entries skipped by the first ScreenScraper pass. It does not rename ROMs or
alter successful metadata. It also removes the two stale gamelist records for
the superseded PSP and PS2 trial filenames. ES-DE must be closed:

```text
python3 ./prepare-esde-metadata-retry.py status
python3 ./prepare-esde-metadata-retry.py apply
python3 ./prepare-esde-metadata-retry.py rollback ~/retroid-pocket-backups/esde-metadata-retry-TIMESTAMP
```

`apply` backs up every gamelist before editing. After applying, run the
multi-scraper for **No metadata** and select only GBA, PSP, and SNES. The two
GBA homebrew binaries Dustline and Engine Lab are not known to public scraper
databases and may remain unmatched; do not substitute similarly named games
from another platform.

`finalize-esde-manual-metadata.py` handles the verified exceptions after that
retry. It installs owner-authored Dustline metadata and artwork, verified SNES
metadata/media for Prince of Persia, and an owner-project screenshot and manual
metadata for the standalone Dustline Engine Lab ROM. It also installs concise
metadata for the skipped Cave Story and OpenTyrian PSP homebrew packages and
extracts their artwork directly from each EBOOT.PBP. Engine Lab and the manual
PSP entries remain excluded from future multi-scrapes. Other media must first be staged under
`~/retroid-pocket-tools/manual-metadata-media`:

```text
python3 ./finalize-esde-manual-metadata.py status
python3 ./finalize-esde-manual-metadata.py apply
python3 ./finalize-esde-manual-metadata.py rollback ~/retroid-pocket-backups/esde-manual-metadata-TIMESTAMP
```

The helper backs up the affected gamelists and every media destination. It does
not alter any ROM. Refresh the local inspector afterward, assign Dustline and
Engine Lab to the desired manual collections, and publish the draft.

### RP6 visual carousel theme

`install-esde-rp6-grid-theme.py` creates a reversible user theme by copying the
built-in Linear theme and overlaying `rp6-grid-theme/`. It provides the earlier
`rp6Grid` layout as a selectable fallback and selects `rp6Stage` by default.
Both variants retain the existing black-and-gold collection home carousel,
including the gold Favorites and Last played icons; the stage pass changes only
the game browser inside a collection.

`rp6Stage` divides that browser into a matte-black wall and glossy floor. A
large, hard-edged gold display shows the selected screenshot or miximage. A
second flipped copy of that live media creates a restrained floor reflection
behind the covers. The seven-cover carousel is raised and bottom-aligned on the
visual floor, with a stronger selected center cover, quieter side covers, and
ES-DE's native per-cover reflections. The gold focus rim applies only to the
selected cover so the row retains a clear hierarchy. It is an
aspect-ratio-preserving silhouette of the selected cover, bottom-anchored at
the same floor baseline; square Game Boy art and tall Steam covers therefore
remain attached to it without stretching. A localized floor mask reduces only
the brighter selected-cover reflection while preserving the side reflections.
The inherited help strip, its backing panel, and the custom paging hint are
hidden. The screen, floor, carousel and reflection baseline move down by `0.08`
of the display into that reclaimed space, with the cover baseline at `0.90`.
Scraped marquee/title art is centered at the top and can overlap the screenshot
frame. The old corner game name is removed, and the active theme defines no
generated text-title fallback.
The installer sets `QuickSystemSelect` to `disabled`, because that earlier
gamelist handler otherwise consumes L1/R1 before the carousel can perform its
five-item jump. Left/Right moves one and Up/Down or L1/R1 moves five. Use B to
return to the collection carousel. ES-DE must be closed
while applying or rolling back:

```text
python3 ./install-esde-rp6-grid-theme.py status
python3 ./install-esde-rp6-grid-theme.py apply
python3 ./install-esde-rp6-grid-theme.py rollback ~/retroid-pocket-backups/esde-rp6-grid-TIMESTAMP
```

`apply` backs up the existing theme target and ES-DE settings before modifying
them. It requires a readable built-in Linear theme from either the AppImage or
the retained ES-DE build tree. Removing or rolling back this theme does not
affect ROMs, gamelists, metadata, saves, or either AppImage.
The first Armada deployment selected `rp6Stage` on 2026-10-26 and is backed up
under `esde-rp6-grid-20261026-175516+0200`. ES-DE loaded it with no theme error
or warning. The follow-up aspect-ratio/reflection correction is backed up under
`esde-rp6-grid-20261026-181315+0200` and also loaded cleanly; owner visual
confirmation remains pending. A follow-up carousel offset aligns the actual
selected cover and its native reflection with the rim's `0.82` floor anchor;
its pre-change backup is `esde-rp6-grid-20261026-181642+0200`.
The adaptive gold cover silhouette is currently disabled for a clean comparison;
the retained element can be re-enabled without rebuilding ES-DE. Preserve
`esde-rp6-grid-20261026-181801+0200` as the pre-disable rollback.
The marquee-aware frontend and downshifted theme were activated on 2026-10-26.
Preserve `esde-marquee-title-fallback-20261026-182927+0200` for the prior
AppImage and `esde-rp6-grid-20261026-182938+0200` for the prior theme. The new
AppImage SHA-256 is
`aa8ef983518ea3ec29b38af8a892a7b9609879a658fdc61d1b95a9de9957bb49`;
startup and theme parsing were clean.
The first fallback was mistakenly configured as a scrolling container, so it
remained visible behind marquee art. A plain-text correction still misdetected
marquees for collection wrappers, so the active theme removes the fallback
element completely. The marquee maximum is `0.768 0.252`, 20 percent below the
preceding pass. Preserve `esde-rp6-grid-20261026-183318+0200` before the first
correction and `esde-rp6-grid-20261026-183629+0200` before this marquee-only
version.

A direct-view touch prototype was compiled and installed on 2026-10-26 with
SHA-256
`58f75ec47774f4334743e7ab4bff36d4c929a16fe1a7ccb6a9e38b857e6834bd`.
It suppressed normal frontend input and raised SIGBUS while being stopped, so
it was rejected and rolled back. The restored AppImage had SHA-256
`aa8ef983518ea3ec29b38af8a892a7b9609879a658fdc61d1b95a9de9957bb49`;
the rollback source is
`esde-gamelist-touch-pre-20261026-193233+0200.AppImage`. Do not reconstruct or
redeploy that direct-view implementation.

The tracked patch now contains its event-loop successor and is applied by
`build-esde-collections-only.sh`. The successor does not intercept existing
input: it observes Linux finger events after normal parsing and converts only a
completed, gated gamelist gesture into mapped keyboard events for the next
event-loop iteration. The initial one-step AppImage had SHA-256
`096a430c642601378cc7b233b4dbe57d22c54d8330bb543e6759f85f1158c71b` and was
activated on 2026-10-26. Its preceding AppImage is preserved at
`~/retroid-pocket-backups/esde-gamelist-touch-successor-pre-20261026-235535+0200.AppImage`.
Startup, library/theme loading, controller enumeration, and absence of a new
coredump were verified; the owner then confirmed touch operation and completed
a clean touch-launched game round trip.

The 2026-10-27 follow-up makes swipe travel proportional. Its AppImage SHA-256
is `d5cb8ed33108a30f4778c13534ae8f587db4b25d2933e4bd84b249c8373e810b`.
The verified one-step AppImage is preserved at
`~/retroid-pocket-backups/esde-gamelist-touch-single-step-pre-20261027-000915+0200.AppImage`,
and the corresponding patch is preserved at
`~/retroid-pocket-backups/esde-gamelist-touch-single-step-20261027-000315+0200.patch`.
The proportional build started cleanly with the virtual controller and no new
coredump. The owner confirmed its result but found its release-only response
disconnected. It is preserved at
`~/retroid-pocket-backups/esde-gamelist-touch-release-distance-pre-20261027-002850+0200.AppImage`;
the matching patch is
`~/retroid-pocket-backups/es-de-3.5-gamelist-touch-release-distance-20261027-002231+0200.patch`.

The game-browser-only direct-drag successor had AppImage SHA-256
`5b739aacf1566081c206e5b173f727519aeb49180358b98769a2cb9e7a16c29f`.
It started through the normal generated autostart service, loaded the full
library and `rp6-visual-grid-es-de` theme in 5.501 seconds, detected the virtual
Xbox controller, and logged no warning, error, or new coredump. The owner
verified the physical touch feel on 2026-10-27. The immediately preceding
direct-drag build is
preserved at
`~/retroid-pocket-backups/esde-gamelist-touch-direct-drag-initial-pre-20261027-003606+0200.AppImage`.

The active follow-up extends the identical direct-drag mechanic to the centered
collection-home carousel while retaining the verified game-browser behavior.
Its AppImage SHA-256 is
`c96bdfe1fce351afd0ee331d4e592f1cced5586ef90dfa5f9ff08b1c5c145d9e`, and the
touch patch SHA-256 is
`c0c58ce859645c153c2720469f77ccee069f704f664d1ce46d3dc37680c8d40f`.
The prior game-only patch is preserved at
`~/retroid-pocket-backups/es-de-3.5-carousel-touch-game-only-20261027-004809+0200.patch`.
The prior AppImage and settings are preserved as
`esde-carousel-home-button-swap-pre-20261027-005342+0200.AppImage` and
`esde-carousel-home-button-swap-pre-20261027-005342+0200-es_settings.xml`.
The attempted `InputSwapButtons=true` change made all physical controls
unresponsive in the owner's first test. It was immediately restored to `false`
and ES-DE was restarted while retaining this touch build. Do not re-enable that
global A/B-and-X/Y swap as the RP6 fix; a narrower A/B remap requires separate
implementation. `es-de-rp6-input.xml` is the deployed replacement: it is a
complete standard ES-DE mapping for virtual-controller GUID
`0300f5a35e040000120b000001000000`, with only A/B button IDs exchanged. X/Y,
directional controls, shoulders, sticks, and triggers retain their defaults,
and `InputSwapButtons` remains false. The file is installed as
`~/ES-DE/settings/es_input.xml`; moving it out of that directory restores the
default mapping. Its SHA-256 is
`fc95d460a459824d91ce501062765309c86aca47d5720831bf11f18d0752d792`.
ES-DE started with the custom map; owner verification of physical input remains
pending. Home touch is owner-verified.
