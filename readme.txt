RETROID POCKET 6 - PERSONAL TINKERING WORKSPACE
================================================

What this is
------------
This folder is a notebook and future automation workspace for my Retroid
Pocket 6. It should make experiments repeatable and keep recovery information
close at hand.

My current setup
----------------
* Internal system: the original Retroid Android installation.
* Android extras: RetroArch and emulator games.
* SD-card system: Armada, a SteamOS-like Linux system based on Fedora.
* Armada accounts/libraries: Steam, Epic, and GOG are connected.
* Armada includes a KDE/Fedora desktop that may later be used for work.
* Known limitation: microphone access in Linux is not yet assumed to work.
  Upstream work for related AYN Odin hardware may help, but its status and
  applicability to the Pocket 6 must be checked before making changes.

Current platform decision
-------------------------
Android is currently the everyday default because it boots considerably
faster, provides immediate access to games, supports the device microphone,
and does not require leaving Steam game mode before doing ordinary tasks.

Before purchasing or configuring an Android frontend such as ES-DE, evaluate
whether Armada could become the primary operating system. The important
questions are:

* Can the built-in microphone be made reliable for normal desktop work and
  communications applications?
* Can boot time be reduced to an acceptable level?
* Can Armada start in KDE desktop mode, or provide a one-step way to reach it,
  instead of always presenting Steam first?
* Can its emulation library offer collections, themes, metadata, and quick
  launching comparable to the proposed Android ES-DE setup?
* Which Android games, applications, hardware integrations, and suspend/resume
  behavior would be lost or degraded by moving primarily to Linux?

Do not make this decision from upstream feature lists alone. Measure the
installed Armada build and test the actual Pocket 6 hardware first.

How to connect while Android is running
---------------------------------------
1. Connect the Retroid to this PC by USB.
2. Enable Developer options and USB debugging on the Retroid if needed.
3. Unlock the Retroid and approve this computer when Android asks whether to
   allow USB debugging.
4. On the PC, run:

       adb devices -l

The device should say "device", not "unauthorized". USB ADB is the preferred
way to identify the device and inspect Android. A previous SSH setup has not
yet been rediscovered or verified.

Safe tinkering habits
---------------------
* Confirm whether Android or Armada is booted before changing anything.
* Capture the current version and configuration before an experiment.
* Make one meaningful change at a time.
* Keep a backup and a rollback plan for anything important.
* Treat bootloader, partition, ABL, firmware, and formatting operations as
  high risk. Read the current Armada instructions first.
* Never place passwords, keys, ROMs, BIOS files, account tokens, or personal
  save data in this repository.

Project files
-------------
* agents.md       Instructions and safety rules for AI/coding agents.
* architecture.md Technical map, constraints, and upstream references.
* armada-inventory-2026-10-14.md
                  Measured Linux hardware/software inventory and platform
                  decision record.
* readme.txt      This human-focused overview.
* scripts\armada Reproducible apply/rollback helpers for the Linux trial.

Current check
-------------
On 2026-10-14, USB ADB access was authorized and an Android baseline was
completed. The device runs Android 13 on build RP6.20260616.144355, has the
12 GB RAM / 128 GB internal-storage configuration, and sees the 256 GB Armada
microSD card. The bootloader reports as unlocked; this is important context
for recovery and security.

RetroArch was upgraded in place from 1.16.0_GIT to the official Libretro
1.22.2_GIT ARM64 build. Existing saves, states, playlists, configuration, and
PS2 memory cards were preserved. A pre-upgrade copy is under:

    backups\retroarch-2026-10-14-before-upgrade

PS2 / GTA Vice City repair
---------------------------
The old LRPS2 core crashed natively while initializing on Android. The PS2
playlist also incorrectly pointed at the PSP core. The repaired setup uses:

* Core: Sony - PlayStation 2 (PCEE2), Android ARM64 nightly from the Libretro
  buildbot.
* Video driver: Vulkan.
* BIOS directory: /storage/emulated/0/RetroArch/system/pcsx2/bios
* Persistent logs: /storage/emulated/0/RetroArch/logs

The Vice City v3.00 disc was tested through the opening cutscene. PCEE2 found
the USA v1.60 BIOS, opened the disc as SLUS-20552, initialized both PS2 memory
cards, and recognized the Retroid controls as a DualShock 2. Launch the game
from History or the Sony - PlayStation 2 playlist; both now select PCEE2.

Do not select LRPS2 for this game on Android. It remains installed only so no
unrelated core data is deleted without a separate decision.

No SSH service was listening in Android on the usual ports (22, 2222, or 8022),
so the remembered SSH access was probably for Armada or is no longer enabled.
USB ADB is currently the verified Android management path.

Armada Linux check
------------------
On 2026-10-14, the SD-card Armada installation was inspected over key-based
SSH. It runs Fedora 44 from the Armada beta bootc image, kernel 7.2.3, KDE
Plasma 6.7.5, Mesa/Turnip 26.2.2 on the Adreno 740, Gamescope, ARM64 Steam,
FEX, Heroic, Firefox, Bazaar, Distrobox, and an uninitialized Waydroid.

The three main decision issues are now understood:

* Desktop-first boot is applied. Armada's boot-time service remains enabled,
  but a persistent drop-in changes its action from default-gamemode to
  default-desktop. ES-DE is now a normal KDE autostart application, so it opens
  after desktop login and exiting it reveals the still-running desktop. Reboot
  and OS-update persistence still need to be tested.
* The microphone hardware and ALSA capture device exist, but the installed
  audio profile defines no microphone source for PipeWire. Upstream PR #432
  supplies an Odin 2 routing design. A reversible Pocket 6 test proved that
  this route is not sufficient: PipeWire received zero samples and direct ALSA
  capture returned an input/output error. The prototype was rolled back.
* Linux takes about 31 seconds to finish system startup and roughly 46 seconds
  to replace the Steam splash with the UI, plus firmware/bootloader time. The
  biggest delays are Armada boot-image synchronization, power service startup,
  and SD-card readiness.

The Linux emulation trial is now installed in the Armada user's home:

* ES-DE 3.5.0 ARM64 AppImage, with Armada's custom system/emulator mappings.
* ARMSX2 nightly-20261011 ARM64 AppImage for PlayStation 2.
* RetroArch 1.22.2 as a user Flatpak, with the missing ARM64 core-download URL
  configured, the Gambatte core installed, and access to the Armada
  home/removable media.
* The current curated ROM set was synchronized over the direct USB link on
  2026-10-16: 454 files / 70,134,952,583 bytes across Game Boy, Game Boy Color,
  NES, SNES, Mega Drive, GBA, N64, PlayStation, PSP, and PS2. Every destination
  source path, size, and SHA-256 matched Armada. Device-managed Steam launchers
  and PSP support/save files remain intentional destination-only files.

ES-DE completed startup using the Adreno 740 at 1920x1080/120 Hz, detected both
playback devices, and loaded the Armada mappings. A Game Boy title now launches
fullscreen through RetroArch/Gambatte. Integrated controller navigation,
gameplay, the RetroArch menu, save/load state persistence, clean exit, and
return to ES-DE were all verified for Game Boy, Game Boy Color, NES, SNES, and
Mega Drive. RetroArch's player-1 left-stick-to-D-pad mapping is verified, with
the physical D-pad remaining active. GBA through mGBA is also verified. The N64
workflow through ParaLLEl N64 is also verified. PlayStation launches and is
playable through Beetle PSX; menu/state/exit handling worked, but native
memory-card persistence was not testable in the selected game and is deferred.
No PlayStation BIOS is present, so this uses Beetle PSX's OpenBIOS fallback and
does not establish full-library compatibility. ES-DE's PPSSPP core, required
open assets, and one PSP image are staged for testing. The first PSP launch was
responsive to the exit hotkey but rendered black using OpenGL. A reversible,
PPSSPP-only Vulkan override is staged for the retest; other systems retain their
verified video path. Vulkan produced the same fully black result, ruling out the
simple backend switch. The unusually minimalist first ISO was moved to a
recoverable backup outside ES-DE, a conventional retail ISO was substituted at
the same test path, and that replacement launched and rendered correctly. The
trial failure was content selection, not a missing core or broken frontend.
Temporary verbose logging was removed; the working PPSSPP-only Vulkan setting
is retained. PSP controls, RetroArch menu access, save/load state, clean exit,
and return to ES-DE are owner-verified.

For PS2, ARMSX2 2.8.3 has initialized its user configuration and accepted the
owner's validated USA v1.60 BIOS. A single PS2 ISO was copied and hash-verified.
The InputPlumber virtual Xbox pad is mapped as a DualShock 2, and the original
ARMSX2 configuration is backed up. ES-DE should use `ARMSX2 (Standalone)` for
PS2; the installed `~/.local/bin/armsx2` wrapper supplies batch/fullscreen mode.
Select+X opens ARMSX2's pause menu, Select+Start exits, Select+R1 saves state,
and Select+L1 loads state. PS2 launch, graphics/audio, all mapped controls,
pause-menu access, save/load state, clean exit, and return to ES-DE are
owner-verified.

Armada cable file transfer
--------------------------
Armada still does not expose Android-style MTP or ADB, but a reversible helper
can now create a direct USB network link to this Windows PC. It was verified
with Windows' built-in USB NCM driver, wired SSH, and a checksum-matched SCP
copy. On Armada, enable it with:

    pkexec ~/retroid-pocket-tools/rp6-usb-transfer.sh enable

Approve the graphical administrator prompt. Windows should then show a
`UsbNcm Host Device`; Armada is reachable over the cable at 169.254.77.1. The
saved SSH alias can retain its existing user/key settings while overriding
only the address:

    ssh -o HostName=169.254.77.1 pocket6-linux
    scp -o HostName=169.254.77.1 "C:\path\to\file" pocket6-linux:~/
    scp -o HostName=169.254.77.1 pocket6-linux:~/path/to/file .

An SFTP client such as WinSCP can use host 169.254.77.1, user `armada`, and the
same private key as the saved SSH connection. This is a network/SFTP link, not
a mounted Windows drive. It does not route traffic or share Armada's Wi-Fi.
The gadget disappears on reboot, or remove it immediately with:

    pkexec ~/retroid-pocket-tools/rp6-usb-transfer.sh disable

The Armada desktop also has an **Enable or Restart USB Cable Transfer** icon.
It opens the graphical administrator-password prompt and reports success or
failure without requiring keyboard input. During the 2026-10-16 PS2 import,
Windows occasionally timed out the first SSH connection while the NCM adapter
and ICMP path remained healthy. A continuous ping to `169.254.77.1` kept the
link active; the 7.70 GiB upload then completed without an SFTP retry. Treat
that as an observed session workaround, not a diagnosed permanent fix.

The tracked helper and further recovery notes are in scripts\armada.

The complete ROM migration used the same cable link. Vice City's former test
filename was replaced in place with:

    Grand Theft Auto - Vice City (USA) (v3.00).iso

ES-DE was not running during the migration, so its next normal launch can scan
the completed library. One 429,977,600-byte fragment from a transient USB
re-enumeration is retained outside the active library under
~/retroid-pocket-backups; it can be removed later after launch checks.

For the microphone, do not reapply the Odin 2 route as though it were a fix.
The stock Android route has now been captured and live-validated. A normal
Sound Recorder session selects the bottom built-in microphone and applies the
`handset-mic` path: `TX DEC0` through `SWR_MIC10`, `DMIC6`, and `DMIC7`.
The next Linux test should adapt this exact RP6 route with a newly captured
Linux mixer baseline and rollback. See
armada-inventory-2026-10-14.md for the full evidence and rollback status.

The initial ES-DE input failure is resolved. InputPlumber exposes the integrated
controls as a virtual Microsoft Xbox Elite controller, which ES-DE and
RetroArch both recognize. RetroArch's udev backend numbers that virtual pad as
index 0 even though Linux exposes it as js1; keep RetroArch player 1 on index 0.
The Pocket 6 face-button labels are X at the top, B at the bottom, Y at the
left, and A at the right. Select+X opens RetroArch's menu and Select+Start exits
back to ES-DE. ES-DE's configurable touch overlay is Android-only, so do not
rely on touchscreen navigation in the Linux build.

Frontend direction
------------------
The controller path and representative workflows are proven, and the full
curated ROM library is now present and hash-verified. On 2026-10-15 the owner
verified a custom ES-DE 3.5.0 build whose home carousel shows only 21 custom
franchise and overlapping genre collections. The original platform systems remain loaded internally for
launching, scraping, metadata, and collection editing, but are hidden from the
home carousel. The normal desktop launcher now selects the tested custom
AppImage. The official ES-DE AppImage remains installed as an immediate
rollback.

All 217 logical games are classified into one or more useful collections, with
443 memberships across GTA Games, Zelda, Gargoyles Quest, Action, Action RPG,
Adventure, RPG, Tactical RPG, Strategy, Shooter, Shoot 'em Up, Platformer,
Beat 'em Up, Fighting, Racing, Sports, Pinball, Puzzle, Rhythm, Simulation,
and Party & Casual.

Custom collections use favorites-first ordering. Press X to toggle a favorite;
favorite entries are shown first in alphabetical order, followed by all other
entries in alphabetical order. The list reorders when the favorite state
changes. The 2026-10-15 rollback for this setting is
`~/retroid-pocket-backups/esde-collections-20261015-160554+0300`.

Press R3 from the collection carousel or any collection to open global search.
Enter one or more title fragments and apply: only matching games remain, and
collections with no matches disappear when viewed from the carousel. Search is
case-, punctuation-, and accent-insensitive; all typed words must match, but
their order does not matter. If the current collection has no match it stays
open as an empty result until B returns to the carousel; ES-DE never chooses a
different collection automatically. A search with no matches anywhere shows a
dedicated message; press R3 again to change or clear it. Clear the text and
apply to restore the full library. Searches last only for the current ES-DE
session. L3 remains random selection. The previous AppImage is backed up under
`~/retroid-pocket-backups/esde-global-search-20261015-165609+0300`.
The initial search build made Start and Select menus microscopic; the corrected
build is active. If this recurs, exit ES-DE and restore that pre-search AppImage.

The anonymous English metadata/artwork scrape completed on 2026-10-15. ES-DE
reported 198 successful and 10 skipped entries out of 208 processed. A targeted
retry after assigning clean search names resolved seven more. The remaining
three were handled deliberately: Dustline is the owner's original GBA racing
homebrew and uses metadata and artwork from its local source project; Dustline
Engine Lab is also in Racing with a local-project screenshot and is excluded
from future multi-scrapes; and the SNES Prince of Persia entry has manually
verified English metadata and artwork. A later no-metadata pass for the
expanded library reported 29 successful and five skipped entries. Cave Story
and OpenTyrian were the only skipped logical games; they now use manual
metadata and artwork extracted from their own PSP EBOOT files. The final
pre-Steam check found descriptions and genres for all 203 ROM launch entries,
194 ratings, and 842 downloaded media files using 350,610,509 bytes. Current
rollback copies are under
`~/retroid-pocket-backups/esde-manual-metadata-20261015-153115+0300` and
`~/retroid-pocket-backups/esde-collections-20261015-153130+0300`.

The selected frontend theme is the reversible `rp6-visual-grid-es-de` overlay.
The collection carousel and game view now share the same polished
black-and-gold background and gold UI accents. The game view uses a smaller
framed screenshot near the top, a large title, and a horizontal five-cover
carousel. The selected center cover is largest; the neighboring and outer
covers progressively shrink without becoming tiny. D-pad or left analogue
Left/Right moves one game. Up/Down and L1/R1 jump five games. Quick system
selection is disabled so it cannot intercept the shoulder buttons; B returns
to the collection carousel. The previous build and theme are backed up under
`~/retroid-pocket-backups/esde-carousel-steam-silent-20261015-224819+0300` and
`~/retroid-pocket-backups/esde-rp6-grid-20261015-224959+0300`. The older 5x2
grid remains recoverable under `esde-grid-row-nav-20261015-033502+0300` and
`esde-rp6-grid-20261015-033504+0300`.
KDE can start the selected ES-DE launcher automatically after login while
remaining active behind it. To stop that behavior without changing the
desktop-first boot policy, run:

    bash ~/retroid-pocket-tools/es-de-desktop-autostart.sh disable

Use the same helper with `enable` to restore it. The first reboot test on
2026-10-15 reached the custom collection-only launcher, but no local controls
or shutdown menu responded. ES-DE logged only a keyboard because Armada had
selected its unsaved `deck-uhid` default, which exposed no SDL/evdev gamepad in
KDE. A graceful remote reboot recovered KDE, and autostart was disabled over
SSH. Repeated KWin atomic-commit warnings also occurred during a later
owner-observed responsive test, so they were not the apparent cause. A
nonpersistent `xbox-series` test recreated virtual `js1`; ES-DE navigation and
A/B worked, and a RetroArch game retained controls, Select+X menu, Select+Start
exit, and return to ES-DE. Armada's system-wide controller tool required an
interactive administrator password, so `/etc/armada/controller.conf` was not
changed. The approved user-scoped replacement runs
`~/retroid-pocket-tools/es-de-desktop-autostart-launch.sh` at KDE login. It
selects `xbox-series`, waits for virtual `js1`, and launches whichever AppImage
`armada-es-de.desktop` selects; if the controller does not appear, it leaves KDE
available. A 2026-10-15 reboot confirmed the wrapper, `js1`, and ES-DE's fresh
Xbox controller detection; the owner then verified that the rebooted launcher
was fully responsive. The earlier helper and legacy link are backed up under
`~/retroid-pocket-backups/controller-autostart-20261015-041827`.
To return to the official build, run
`bash ~/retroid-pocket-tools/activate-esde-collections-only.sh official` while
ES-DE is closed. Use the same helper with `activate` to restore the custom
build. Simple touch remains a high priority based on the Android RetroArch
experience. ES-DE's Linux source may be modified, but its mobile touch-overlay
implementation is not in the public repository, so Linux touch would be our
own implementation.

Storefront integration
----------------------
On 2026-10-15 the 12 locally installed Steam games were added without copying
their game data or exposing a Steam tile. ES-DE holds copies of Steam's Linux
`.desktop` shortcuts under `~/ROMs/steam`; Steam still owns authentication,
installation, updates, compatibility layers, cloud saves, and the actual game
files. Each entry has English metadata, a cover, and a screenshot. Public Steam
Store data supplies current titles where available; the delisted GRID (2008)
uses explicit verified metadata and Steam's local artwork cache.

The Bastion pilot launched successfully. A cold launch was slow: Steam appeared
after about 40 seconds and the game roughly one to two minutes later, with
normal ES-DE navigation remaining responsive during the wait. This is Steam
startup/compatibility preparation rather than ROM copying. The KDE autostart
wrapper now launches `steam -silent` asynchronously just before ES-DE, so Steam
warms in the background without opening its normal library window. It remains
running for faster launches and should leave ES-DE visible when a game exits.
If Steam credentials ever need attention, Steam may still show its login UI.
The imported library contains 217 logical entries and 443 overlapping
collection memberships.

Steam launches are intentionally foreground from ES-DE's perspective. The
Pocket 6 Steam system calls `~/retroid-pocket-tools/launch-steam-game.sh`, which
holds a single-launch lock and watches Steam's tracked-process lifecycle. ES-DE
stays in its launch/wait state from the initial request through downloads or
compatibility preparation, gameplay, and final game exit. This prevents a ROM
or second Steam game from being launched while the first request is pending.
The stock `.desktop` shortcuts and Steam game files are unchanged. Manage the
override while ES-DE is closed with:

    python3 ~/retroid-pocket-tools/configure-esde-steam-launch-guard.py status
    python3 ~/retroid-pocket-tools/configure-esde-steam-launch-guard.py apply
    python3 ~/retroid-pocket-tools/configure-esde-steam-launch-guard.py rollback ~/retroid-pocket-backups/esde-steam-launch-guard-TIMESTAMP

The initial rollback is
`~/retroid-pocket-backups/esde-steam-launch-guard-20261015-230606+0300`.

For the duration of each guarded launch, the wrapper loads
`force-steam-game-fullscreen.js` into KWin. It watches for the actual Proton
game class (`steam_app_*`), then activates that window, removes its decoration,
sizes it to the display, and keeps it above the KDE panel. This implements
borderless fullscreen without changing the game's own display-mode setting and
does not target Steam download/login dialogs, ES-DE, or Plasma components. The
script unloads automatically when the game exits. The pre-fullscreen wrapper is
backed up under
`~/retroid-pocket-backups/esde-steam-fullscreen-20261015-231505+0300`.

Use the tracked helper while ES-DE is closed:

    python3 ~/retroid-pocket-tools/import-steam-esde.py status
    python3 ~/retroid-pocket-tools/import-steam-esde.py plan
    python3 ~/retroid-pocket-tools/import-steam-esde.py import --all
    python3 ~/retroid-pocket-tools/import-steam-esde.py rollback ~/retroid-pocket-backups/esde-steam-import-TIMESTAMP

`status` checks only locally installed manifests with matching desktop
shortcuts and verifies launcher, metadata, cover, and screenshot completeness.
The completed import backup is
`~/retroid-pocket-backups/esde-steam-import-20261015-221749+0300`; the matching
collection rollback is
`~/retroid-pocket-backups/esde-collections-20261015-221758+0300`.

Local library inspector
-----------------------
A read-only development dashboard for the active Armada library is available
on the management PC. From this repository, start it with:

    .\tools\library-inspector\start.ps1

It opens a localhost-only browser view of the installed custom collections,
games, favorites, metadata and artwork. Search and platform filters apply
locally. Diagnostic views expose uncategorized games, missing gamelist entries,
missing core metadata or artwork, missing game files, invalid collection
memberships and XML parse errors. Refresh reads the live ES-DE gamelists,
collection files and file presence over `pocket6-linux`; it never launches a
game or writes to Armada. Only visible artwork is transferred and cached.
Use `-UseCachedSnapshot` when Armada is offline. Local snapshots and artwork
remain under `tools\library-inspector\.cache` and are excluded from Git.

Epic and GOG remain deferred. For those providers:

* Read-only inventory the locally installed games; do not collect account
  credentials, tokens, or the owner's uninstalled cloud library.
* Reuse Heroic's `heroic://launch` desktop shortcuts after verifying the
  Armada-specific launch path.
* Keep Steam and Heroic responsible for authentication, installation, updates,
  compatibility layers, and cloud saves. ES-DE remains only the visible
  launcher and collection frontend.
* Re-run the collection generator so matching titles enter the existing
  overlapping categories. Source systems must remain hidden by
  `CollectionOnlySystemView`.
* Scrape PC metadata/artwork separately and manually correct misses or
  duplicates. Test one installed game from Epic and GOG for launch, controller
  input, clean exit, focus restoration, and return to ES-DE before importing
  the rest.

If ES-DE proves unsuitable, a device-specific frontend is feasible. The
proposed design uses Qt Quick/QML for a fast fullscreen UI with native touch,
SDL2 for the integrated controller, and a small launcher/indexer for RetroArch
and standalone emulators. Start with one complete test: display one game,
navigate with the controller, select by touch, launch RetroArch, return focused,
and exit safely to KDE. Add scanning, artwork, metadata, favourites, and custom
collections only after that works. The proposed decision and alternatives are
in docs\adr\ADR-001-retroid-specific-game-frontend.md.

Local ROM-library staging
-------------------------
The copied library is now organized under ROMs using ES-DE's conventional
lowercase system folders. It contains 454 files (65.32 GiB) across Game Boy,
Game Boy Color, Game Boy Advance, NES, SNES, Nintendo 64, Mega Drive/Genesis,
PlayStation, PSP, and PlayStation 2. No exact duplicate files were found. Three
PlayStation descriptor anomalies were repaired with the original files retained
under backups\rom-organization-2026-10-14. All CUE and M3U references now
validate and the multi-track archive passes a complete integrity test. See
rom-library-inventory-2026-10-14.md for the aggregate inventory and completed
organization record.

The complete ROM/ROMs trees, BIOS, backups, downloads, and raw captures are
excluded by .gitignore. This workspace is not currently an initialized Git
worktree, but the exclusions protect it if Git is initialized later. Keep an
independent original copy until the proposed organization has been reviewed
and representative games have been retested.
