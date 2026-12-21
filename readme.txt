# Retroid Pocket 6 workspace

This repository is the owner-facing notebook and tool collection for the owner's
Retroid Pocket 6. It covers both operating systems on the handheld:

- stock Android on internal storage;
- Armada Linux on the SD card, currently Fedora 44 with KDE Plasma.

It does not contain the ROM library, BIOS files, account data, or emulator
payloads. Those stay outside Git.

This file is the starting point: what is installed, how to launch the everyday
tools, and where to look when something needs maintenance. Dated experiments
and diagnostic evidence live in the linked technical notes instead of here.


## Start here

### Open the local Library Inspector

On the Windows management PC, open PowerShell in this repository and run:

```powershell
.\tools\library-inspector\start.ps1
```

Then open:

    http://127.0.0.1:8765/

The inspector starts from its last complete cached snapshot, so the dashboard
appears without waiting for the handheld. Use **Refresh from device** in the
page when Armada is booted and reachable.

The inspector compares the canonical Windows library with the Armada deployment
by relative path, size, and SHA-256. Its normal mode is read-only. Do not start
it with `-EnableLibraryChanges` unless you deliberately want its allowlisted
deploy/download/remove controls for the stable retro platforms.

More detail: `tools/library-inspector/README.md`


### Connect to Armada over Wi-Fi

Armada must be the operating system currently booted on the Pocket 6.

```powershell
ssh pocket6-linux
```

The saved SSH host supplies the normal user, key, and Wi-Fi address. If the
address has changed, inspect the current network state on the handheld in KDE
and update the SSH host entry rather than scattering literal addresses through
scripts.


### Connect to Armada over USB

On the Pocket 6, enable the USB network gadget from its KDE shortcut, or from
an Armada terminal:

```bash
sudo ~/retroid-pocket-tools/rp6-usb-transfer.sh enable
```

Then connect from Windows through the fixed cable address:

```powershell
ssh -o HostName=169.254.77.1 pocket6-linux
```

Check or stop the gadget on Armada with:

```bash
~/retroid-pocket-tools/rp6-usb-transfer.sh status
sudo ~/retroid-pocket-tools/rp6-usb-transfer.sh disable
```

The USB link is an SSH/SFTP network connection, not a mounted drive. It is the
preferred path for large or repeatable transfers because its address is stable.


### Connect while Android is booted

Armada SSH is unavailable while Android is running. Use Android's developer
connection instead:

```powershell
adb devices -l
adb shell
```

Check the device shown by `adb devices` before copying or changing anything.
Android and Armada are separate boots and should never be assumed to be
reachable at the same time.


## Current setup at a glance

Reviewed on 2026-10-25; volatile state should still be rechecked before making
changes.

- KDE is Armada's default session. Exiting ES-DE returns to the desktop.
- KDE autostart launches ES-DE through an InputPlumber preflight that selects
  the `xbox-series` virtual controller target.
- The active frontend is the custom collection-only ES-DE AppImage. Platform
  systems remain loaded internally, but the home screen shows curated genre,
  franchise, and Settings collections instead of platform tiles.
- The local Library Inspector also exposes read-only **Favorites** and
  **Last played** smart collections. Last played contains at most 20 games,
  newest first. The active custom ES-DE AppImage supports the same two views.
  They become visible on Armada after the next manual **Publish to Armada**
  enables the matching ES-DE setting.
- RetroArch handles the established retro systems. ARMSX2 is the established
  PS2 path. RPCS3 and Vita3K remain experimental rather than supported library
  targets.
- Installed Steam games are exposed through curated collection entries. Steam
  starts on demand and the launch wrapper keeps ES-DE in its launch state until
  the game exits. Epic and GOG imports remain deferred.
- The Settings collection contains Screen Mirroring and Bluetooth Headphones
  utilities. Both are toggles and manage their own audio routing.
- Linux touch is enabled on the collection home carousel and inside collection
  game browsers. The visible row follows a horizontal drag immediately, updates
  selection as items cross the center, and uses release velocity for a short
  continuation before snapping. A center-item tap opens the selected collection
  or game. Menus still require physical controls.
- Linux microphone capture is not working. Prior speculative routes were rolled
  back and must not be treated as fixes.

For the full current topology and component boundaries, see `architecture.md`.
For the dated hardware/software baseline, see
`armada-inventory-2026-10-14.md`.


## Using the Armada frontend

### Starting and stopping ES-DE

ES-DE normally opens after KDE login. To inspect or change that behavior on
Armada:

```bash
~/retroid-pocket-tools/es-de-desktop-autostart.sh status
~/retroid-pocket-tools/es-de-desktop-autostart.sh enable
~/retroid-pocket-tools/es-de-desktop-autostart.sh disable
```

To start the frontend manually while keeping the controller preflight, run:

```bash
~/retroid-pocket-tools/es-de-desktop-autostart-launch.sh
```

Do not make the raw AppImage the normal launch path. The wrapper is what asks
InputPlumber for the virtual Xbox controller and waits for it before ES-DE
starts.

To switch between the custom and official ES-DE AppImages, first exit ES-DE and
then use:

```bash
~/retroid-pocket-tools/activate-esde-collections-only.sh status
~/retroid-pocket-tools/activate-esde-collections-only.sh activate
~/retroid-pocket-tools/activate-esde-collections-only.sh official
```

`activate` selects the custom collection-only build. `official` selects the
untouched upstream AppImage as the rollback path.


### Controls worth remembering

The physical face-button labels are:

- X at the top;
- B at the bottom;
- Y on the left;
- A on the right.

In ES-DE, using the RP6-specific controller map:

- B confirms or opens the selected item; A cancels or returns.
- X toggles a favorite; favorites sort ahead of other titles.
- R3 opens global title search; L3 selects a random game.
- Left/Right moves one cover.
- Up/Down and L1/R1 move five covers.

In RetroArch:

- Select+X opens the menu.
- Select+Start exits the game and returns to ES-DE.
- Both the D-pad and left analogue stick provide player-one direction input.


### Bluetooth headphones

The **Bluetooth Headphones** entry in the Settings collection is the normal
frontend control. It currently targets the paired JLab headphones.

First selection:

- starts the user Bluetooth audio manager;
- enables Bluetooth if needed;
- connects the saved headphones;
- selects the A2DP playback profile;
- makes the headphones the default output;
- moves current audio streams to them;
- keeps correcting the route when a game creates a new stream.

Selecting it again disconnects the headphones and restores the output that was
active before the manager started. The owner verified frontend and game audio
through this path on 2026-10-25.

Useful read-only checks from an Armada terminal:

```bash
python3 ~/retroid-pocket-tools/configure-esde-bluetooth.py status
systemctl --user status rp6-bluetooth-headphones.service
wpctl status
```

If Bluetooth and Miracast are both available, stop Miracast before selecting a
Bluetooth route. The most recently activated audio-routing manager otherwise
wins.


### Screen mirroring

Select **Screen Mirroring** in Settings to start GNOME Network Displays, choose
the TV, and let the manager route audio to the Miracast sink. Select the entry
again to stop casting and restore the normal output.

Read-only integration check:

```bash
python3 ~/retroid-pocket-tools/configure-esde-miracast.py status
```

The ES-DE entry intentionally launches in the background. A foreground version
left the frontend on a black launch surface and should not be restored.


## Library and storage model

There are three distinct layers:

1. `D:\ROMS` is the canonical full ROM collection on Windows.
2. Android and Armada contain curated deployment subsets for actual play.
3. This repository contains documentation and tooling only.

`ROMs\_inbox` inside the repository is an ignored intake/staging area, not the
library of record. A title can be removed from a handheld without removing it
from the canonical collection.

The Library Inspector uses these labels:

- **Exact match**: canonical and deployed files match by path, size, and hash.
- **Not deployed**: present in `D:\ROMS`, absent from Armada.
- **Missing from canonical**: present on Armada, absent from `D:\ROMS`.
- **Different**: the same logical path exists on both sides but does not match.

Automatic changes are deliberately narrow. GB, GBC, GBA, NES, SNES, Mega
Drive, and N64 are allowlisted when mutation mode is explicitly enabled. PSX,
PSP, PS2, and PS3 always require a manual, reviewed workflow. ES-DE must be
closed before a managed removal, and removal requires an exact canonical
recovery copy.

Never commit or print private BIOS files, ROM payloads, account material, SSH
keys, tokens, or passwords.


## Maintaining the frontend

The authoritative script sources live in `scripts/armada/`. Installed working
copies live in `~/retroid-pocket-tools/` on Armada. Editing a repository file
does not automatically update the device copy.

Most configurators support a read-only `status`, a backed-up `apply`, and a
`rollback` command. Their backups are stored under:

    ~/retroid-pocket-backups/

Always exit ES-DE before applying or rolling back frontend configuration. ES-DE
can rewrite gamelists and collection files when it closes, so modifying them
under a running process risks losing either the old or new version.

Common read-only checks:

```bash
python3 ~/retroid-pocket-tools/configure-esde-collections.py status
python3 ~/retroid-pocket-tools/configure-esde-bluetooth.py status
python3 ~/retroid-pocket-tools/configure-esde-miracast.py status
~/retroid-pocket-tools/activate-esde-collections-only.sh status
~/retroid-pocket-tools/es-de-desktop-autostart.sh status
```

Collection membership is now manual. In the local Library Inspector, drag a
game card onto a sidebar collection to add it. While browsing a collection,
open a game and use **Remove from this collection** to remove that membership;
the same action is not shown in **All games**. Use **Manage collections** to
create, rename, reorder, or delete collections and for bulk checkbox editing.
Each edit is saved to the local manual draft and previewed immediately; it does
not touch Armada.

Use the separate **Publish to Armada** button only when the draft is ready.
Publishing requires ES-DE to be closed, verifies the Pocket 6, backs up the
current settings and collection files, writes the draft, validates it, and
refreshes the local snapshot. **Refresh from device** remains device-to-PC only.

The device-side equivalent is an intentional write operation:

```bash
python3 ~/retroid-pocket-tools/configure-esde-collections.py apply
```

Use it only after publishing or copying both the script and its
`esde-collections.json` manifest to `~/retroid-pocket-tools/`, reviewing the
status output, and closing ES-DE. It applies the manual manifest; it no longer
classifies games from names or scraped genres.

Detailed tool usage, installation commands, and rollback syntax are in
`scripts/armada/README.md`.


## Emulator status

This is a practical support summary, not a compatibility promise.

- December 21, 2026. Launch games normally in ES-DE. PSP uses 4x resolution.
  PS1 uses Beetle PSX HW with Skip BIOS, native pixel art profiles and 4x
  for 3D. Use in-game saves. The HW core now has its own memory cards.
  NES uses Mesen 2. Super Castlevania IV, Chrono Trigger and Super Metroid
  use bsnes with 4x HD Mode 7. Other SNES titles stay on Snes9x.
- ARMSX2 3.0.4 uses 2x for Katamari Damacy, Soulcalibur III, Okami and
  Dragon Ball Z Budokai Tenkaichi 4. The rest keep native resolution.
  See [settings and rollback](emulator-profiles-2026-12-21.md) and
  [the earlier emulator update](emulator-update-2026-12-21.md).
- The earlier RetroArch cores were owner-verified for Game Boy, Game Boy Color, NES,
  SNES, Mega Drive, GBA, N64, PlayStation, and the selected PSP setup.
- ARMSX2 2.9 was owner-verified with GTA Vice City, including graphics/audio,
  controls, pause menu, save/load state, exit, and return to ES-DE. Its BIOS,
  disc image, and private rollback archive must stay out of Git and logs.
- RPCS3 is experimental. Terraria, Skyrim, and Dark Souls II have produced
  useful ARM64 compatibility evidence, but the owner does not classify any
  current PS3 trial as playable. Do not promote one based only on a boot or a
  short gameplay run.
- Vita3K is a standalone experiment and is not integrated into ES-DE. The
  vitaSnake homebrew test demonstrated graphics, controls, and audio through the
  pinned build.
- Steam integration covers already installed games only. Steam owns downloads,
  authentication, updates, compatibility layers, and cloud saves.
- Epic and GOG remain deferred until one installed title from each provider has
  passed launch, controller, exit, focus, and ES-DE-return checks.

Keep title-specific RPCS3/Vita3K investigation in their dated notes rather than
expanding this overview.


## Known limitations and recovery rules

- Linux touch is intentionally narrow: drag the centered collection carousel or
  lower game carousel directly, release to coast briefly and snap, or tap the
  selected center item to open it. Total movement is capped at eight items. Use
  the physical controls for menus, paging, search, and recovery.
- The Linux microphone has no working PipeWire source. The rejected
  `SWR_MIC7`/`DMIC3` trial returned zero samples and ALSA errors. Do not reapply
  it. Capture the stock Android `handset-mic` baseline before another route
  experiment.
- If ES-DE starts without controls after a reboot, return to KDE or connect over
  SSH and check the autostart preflight plus the InputPlumber target. Do not
  diagnose the frontend before confirming the virtual Xbox device exists.
- If RPCS3 appears frozen during its first frontend launch, check its log for
  `Finished loading theme`; initialization has previously taken several
  minutes.
- Back up an affected configuration before any difficult-to-reverse change.
  Use the named backup produced by the relevant configurator for rollback.
- Flashing, repartitioning, rooting, bootloader changes, formatting, and system
  file replacement require a separate explicit review and approval. None are
  routine repository operations.


## Where information belongs

- `readme.txt` — this human-centered start and daily-use guide.
- `architecture.md` — current technical topology, boundaries, and component
  relationships.
- `agents.md` — operating constraints and the latest durable working context
  for coding agents.
- `scripts/armada/README.md` — command-level Armada tooling and rollback guide.
- `tools/library-inspector/README.md` — Library Inspector behavior and flags.
- `armada-inventory-2026-10-14.md` — dated Armada baseline and later trial
  changes.
- `rom-library-inventory-2026-10-14.md` — dated library inventory.
- `docs/adr/` — architecture decisions and alternatives considered.
- `rpcs3-*.md`, `vita3k-armada-trial-2026-10-16.md`, and
  `rp6-microphone-*.md` — focused experiment records and evidence.

When current behavior changes, update this guide only if the owner workflow or
supported-state summary changes. Put raw logs, trial chronology, rejected
settings, hashes, and title-by-title evidence in a focused dated note.
