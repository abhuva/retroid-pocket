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
atomic temporary-name/rename sequence, and verifies every destination SHA-256:

```text
powershell -File .\sync-roms-over-usb.ps1 -SourceRoot ..\..\ROMs
```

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

If `/usr/bin/steam` exists and no Steam process is running, the same preflight
starts `steam -silent` asynchronously before ES-DE. ES-DE does not wait for it.
This warms Steam without opening its normal library window while leaving the
Steam-generated game shortcuts and Steam's provider responsibilities unchanged.

The stock Steam system launches in the background, allowing ES-DE to accept a
second game while Steam is still preparing the first. `launch-steam-game.sh`
instead holds an exclusive per-user lock, submits the desktop launcher's app ID,
and follows Steam's tracked-process log until the game leaves its running list.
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

Status: the 2026-10-14 real-signal test failed and was rolled back. The source
opened but delivered no samples, and direct ALSA capture returned
`Input/output error`. Do not treat this prototype or the Odin 2 route as a
working Pocket 6 microphone fix.

`rp6-microphone-prototype.sh` creates a user-level PipeWire source for the
existing ALSA capture device and applies the internal-DMIC mixer route from
Armada PR #432:

```text
bash ./rp6-microphone-prototype.sh status
bash ./rp6-microphone-prototype.sh apply
bash ./rp6-microphone-prototype.sh rollback
```

The script does not record audio. `apply` automatically rolls back if PipeWire
fails or the new source does not appear. `rollback` removes only the prototype
file and restores the exact mixer values captured before the first test.

This is intentionally not enabled as a persistent login service. Stock Android
has since confirmed that its normal `handset-mic` path uses `SWR_MIC10` with
DMIC6/DMIC7 through DEC0; the separate speaker/back mic uses `SWR_MIC6` with
DMIC2/DMIC3. Before changing this script's route, capture the baseline values
for every additional Linux control and extend rollback accordingly. Automatic
internal/headset switching should be added only after direct ALSA and real
application capture both pass.

## ES-DE and PS2 trial

`install-emulation-trial.sh` installs pinned official ARM64 releases in the
user's home without changing the bootc image:

- ES-DE 3.5.0 from the official ES-DE GitLab package;
- ARMSX2 nightly-20261011 from the official ARMSX2 GitHub release, verified
  against its published SHA-256 digest;
- Armada's ES-DE mappings pinned to the inspected upstream commit;
- desktop entries and an empty `~/ROMs/ps2` directory.

It does not copy ROMs, BIOS files, saves, or Steam shortcuts. Existing files
with the two destination AppImage names or Armada mapping names are replaced,
so inspect those paths before rerunning it on a configured installation.

`configure-armsx2-trial.sh` configures ARMSX2 after its `-testconfig` mode has
created `~/.config/ARMSX2` and an owner-provided, validated 4 MiB BIOS has been
placed at `~/.config/ARMSX2/bios/ps2-bios.bin`. The BIOS is deliberately not
included in this repository or script. It backs up `PCSX2.ini`, maps the
InputPlumber virtual Xbox pad as a DualShock 2, enables fullscreen/fast boot,
and installs `~/.local/bin/armsx2` so ES-DE launches the AppImage in batch mode.

- Select+X opens ARMSX2's pause menu;
- Select+Start exits back to ES-DE;
- Select+R1 saves and Select+L1 loads the current state slot.

`install-retroarch-trial.sh` installs the current Flathub ARM64 RetroArch into
the user's Flatpak installation, grants access to the Armada home/removable
media, supplies Armada's missing Linux ARM64 core-updater URL, and installs the
verified Gambatte, Mesen, Snes9x, Genesis Plus GX, mGBA, ParaLLEl N64, Beetle
PSX, and PPSSPP cores required by ES-DE's default mappings for the staged
systems. It also applies the tested Pocket 6 fullscreen and InputPlumber
controller settings. Without an owner-provided PlayStation BIOS, Beetle PSX
uses OpenBIOS, which may have lower compatibility than verified original
firmware. PPSSPP needs no BIOS, but it does require helper assets; the script
installs Libretro's verified `PPSSPP.zip` system-file package.

- RetroArch udev pad index 0 (the usable virtual Xbox controller);
- both the D-pad and left analogue stick provide directional input;
- Select+X for the RetroArch menu;
- Select+Start to exit back to ES-DE.

The core downloads use Libretro's changing `latest` URL but fail closed unless
each extracted ARM64 binary matches its digest observed on 2026-10-14. The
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
`.before-rp6-vulkan-trial`. Other cores keep the global RetroArch video driver.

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

`configure-esde-collections.py` creates the owner's overlapping franchise/genre
library as custom collections. Run it as the normal Armada user while ES-DE is
closed:

Exit ES-DE through its own UI before applying changes. A managed-service stop
of the custom build on 2026-10-15 ended in a coredump, although the subsequent
restart was healthy and no configuration or library data was lost.

```text
python3 ./configure-esde-collections.py status
python3 ./configure-esde-collections.py apply
python3 ./configure-esde-collections.py rollback ~/retroid-pocket-backups/esde-collections-TIMESTAMP
```

The configured groups are GTA Games, Zelda, Gargoyles Quest, Action, Action
RPG, Adventure, RPG, Tactical RPG, Strategy, Shooter, Shoot 'em Up,
Platformer, Beat 'em Up, Fighting, Racing, Sports, Pinball, Puzzle, Rhythm,
Simulation, and Party & Casual. Classification is reproducible and
overlapping, so hybrids appear in every useful genre. Demon's Crest is
intentionally included with Gargoyles Quest. PlayStation playlists are treated
as one launch entry and their referenced BIN/CUE support files are not
separately listed.

`apply` first backs up the existing ES-DE settings and collections under
`~/retroid-pocket-backups`. With the custom frontend build it enables the flat,
collection-only home view, sorts favorites first and names ascending within
both favorite states, and sets up a lean English ScreenScraper pass
(metadata, ratings, covers, screenshots, marquees, and generated miximages).
It disables large ancillary downloads such as videos, manuals, fanart, back
covers, 3D boxes, and physical media. It does not launch ES-DE or start
scraping.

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
explicit audited fallback. After importing, run
`configure-esde-collections.py apply` before restarting ES-DE.

`es-de-3.5-collections-only.patch`, `es-de-3.5-grid-paging.patch`,
`es-de-3.5-grid-row-navigation.patch`, `es-de-3.5-carousel-five-jump.patch`,
`es-de-3.5-global-search.patch`, and
`es-de-3.5-global-search-menu-scale-fix.patch`, together with
`build-esde-collections-only.sh` provide
the owner-specific flat home view that stock ES-DE does not support. The patch
adds an opt-in `CollectionOnlySystemView` setting. When enabled, original game
systems remain loaded for launching, scraping, metadata and collection editing,
but only discrete custom collections are shown in the home carousel and quick
system navigation. If no custom collection is available, it safely falls back
to the normal system view.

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
not alter any ROM. Re-run `configure-esde-collections.py apply`
afterward so Dustline and Engine Lab both enter Racing Games.

### RP6 visual carousel theme

`install-esde-rp6-grid-theme.py` creates a reversible user theme by copying the
built-in Linear theme and overlaying `rp6-grid-theme/`. It then selects the
`rp6Grid` variant. The home carousel retains the Linear layout but adopts the
same polished black-and-gold background and gold accents as the game view. Game
collections add a smaller framed screenshot/miximage near the top, a large
title, and a horizontal carousel of five covers in the lower half. The selected
center cover is largest, with a symmetric size falloff toward the sides.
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
