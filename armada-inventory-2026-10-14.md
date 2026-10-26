# Armada Linux inventory — Retroid Pocket 6

Inspection date: 2026-10-14 (Europe/Berlin)

This is a read-only baseline of the Armada installation currently on the
microSD card. Values may become stale after an Armada, Steam, kernel, or
firmware update. Identifiers, account data, Wi-Fi details, and game filenames
are deliberately omitted.

## Executive result

Armada is already a capable desktop and gaming OS on this Pocket 6, but it is
not yet a complete replacement for Android for the owner's current workflow.

- Desktop-first boot is technically straightforward. Armada intentionally
  resets SDDM to Steam Gaming Mode at every boot; an `/etc/systemd` override
  can instead select KDE Plasma persistently without modifying the immutable
  OS image.
- The microphone blocker is real and specifically located. The kernel exposes
  an ALSA capture PCM, but the installed UCM profile defines no active capture
  device, so PipeWire exposes no microphone source. An open upstream Odin 2 PR
  implements the missing routing, but Pocket 6 compatibility is not yet
  validated.
- Boot is materially slower than Android. Linux reports about 31 seconds to
  finish system startup and the Steam splash disappears around 46 seconds
  after the kernel clock starts. Firmware/bootloader time is additional.
- Linux ES-DE is available free of charge and Armada Store can install it with
  Armada-specific emulator mappings. It supports the desired cross-platform
  collections and theming, but Armada calls its current emulator integration
  work in progress and expects manual setup.

The sensible next step is a small Linux trial rather than buying or rejecting
the Android app immediately: configure desktop-first boot, test a reversible
Pocket 6 microphone prototype, install ES-DE plus only the required emulators,
and compare the resulting daily workflow with Android.

## Installed platform

| Area | Observed state |
| --- | --- |
| Device | Retroid Pocket 6; device tree reports `retroidpocket,rp6` and Qualcomm SM8550/QCS8550 |
| CPU | 8-core Snapdragon 8 Gen 2 topology: 3× Cortex-A510, 2× Cortex-A710, 2× Cortex-A715, 1× Cortex-X3 |
| Memory | Approximately 11 GiB usable; zram swap is 11.2 GiB |
| Distribution | Fedora Linux 44, bootc/OSTree image |
| Armada image | `ghcr.io/armada-os/armada:beta` deployment |
| Kernel | `7.2.3`, ARM64, PREEMPT build dated 2026-09-13 |
| Desktop | KDE Plasma 6.7.5 on Wayland; Plasma Mobile is also installed |
| Game session | Gamescope 3.16.28-ogc1+ with ARM64 Steam, FEX 2608, and Proton support |
| Graphics | Mesa 26.2.2 Turnip for Adreno 740; Vulkan 1.4 device path works |
| Display | Internal DSI panel at 1080×1920, 120 Hz; Gamescope rotates it to landscape |
| Root model | Immutable composefs/bootc root; persistent state under `/etc`, `/var`, and the home directory |

The installed deployment is on Armada's beta channel. `rpm-ostree status`
identified the deployment but then hit a metadata assertion, and full `bootc
status` requires administrator authentication. Update/rollback health therefore
needs a separate administrator-level check before applying an OS update.

## Storage topology

Armada is entirely on the approximately 256 GB microSD card:

| Partition | Size | Filesystem | Purpose |
| --- | ---: | --- | --- |
| SD p1 | ~501 MB | FAT | Armada EFI boot partition |
| SD p2 | ~1 GB | ext4 | `/boot` |
| SD p3 | ~237 GB | Btrfs | Armada system state, home, applications, and games |

The Btrfs volume had about 87 GB used and 150 GB available (37% used). The
Android UFS partitions were visible as block devices but were not mounted by
Armada. This is a useful separation boundary: routine Linux work does not need
to touch Android data.

Two loop devices provide the FEX guest root filesystem and its Mesa overlay.
The tiny composefs root showing as full is normal for an immutable bootc image;
it is not evidence that the SD card is out of space.

## Boot and session behavior

### Measured boot

`systemd-analyze` reported:

- kernel: 0.576 seconds
- initrd: 4.210 seconds
- userspace: 26.134 seconds
- system startup total: **30.921 seconds**
- `graphical.target`: 18.414 seconds into userspace
- Gamescope session start: about 23.3 seconds
- Steam splash start: about 30.6 seconds
- Steam splash displaced, a useful proxy for UI readiness: about **46.3
  seconds**

These clocks begin after earlier device firmware/bootloader work, so perceived
button-to-interface time is longer. No system or user units were failed.

The largest systemd delays were:

- `armada-bootimg-sync.service`: 11.253 seconds
- `upower.service`: 9.638 seconds
- SD partitions becoming ready: roughly 8.5–9 seconds

Moving Armada to internal storage might reduce some SD-related delay, but it
would increase boot/storage risk and is not justified until the software
workflow itself has been proven.

### Why Steam always appears first

SDDM is the display manager. The base configuration selects
`gamescope-session-steam.desktop`. When Desktop Mode is selected, Armada writes
`/etc/sddm.conf.d/zz-steamos-autologin.conf` to select
`armada-plasma.desktop`, but the enabled `armada-session-default.service`
deliberately resets that file to Gaming Mode on every boot.

The reset is not an architectural limitation. A persistent systemd drop-in
could safely replace the service command with:

```text
/usr/libexec/armada/session-control default-desktop
```

Another policy option is to disable the reset service and preserve whichever
session was selected last. No startup change was made during this inspection.

## Audio and microphone

### What works

- PipeWire 1.6.8, WirePlumber 0.5.14, and PipeWire-Pulse are running.
- ALSA card 0 is named `AYN-Odin2`, driven by `snd_soc_sc8280xp`.
- Speaker and headphone playback sinks are exposed.
- ALSA exposes capture hardware at `hw:0,2` (`MultiMedia3 Capture`).
- Mixer controls for the digital microphones, ADCs, and the shared capture
  path exist.

### Exact blocker

PipeWire exposes no microphone source. The active HiFi profile reports two
sinks and zero sources, so applications and browsers cannot select a real
input. The only Pulse sources are output-monitor nodes.

The installed file `/usr/share/alsa/ucm2/AYN/Odin2/HiFi.conf` enables the
shared capture mixer but has its headset microphone section commented out and
contains no internal microphone device. Switching to the generic Pro Audio
profile could expose the raw PCM, but it would not supply the missing Pocket 6
physical routing and is not a complete fix.

The kernel successfully loads the Pocket 6 ADSP firmware and registers the
codec/card. It also logs a SoundWire port mismatch and one clock-stop timeout,
which should be rechecked while validating any routing patch.

### Upstream path

[Armada PR #432](https://github.com/armada-os/armada/pull/432) is still open.
It adds one stable UCM capture source and switches the physical route between
the internal digital microphone and wired-headset ADC. It was validated on an
AYN Odin 2 with the same PipeWire and ALSA package generations. A contributor
explicitly noted that RP6 compatibility still needs to be built and tested.

This provides a strong design and likely mixer recipe, not proof that the
Pocket 6 uses the same microphone channel. A safe Pocket 6 experiment requires:

1. Back up the installed UCM files and current mixer state.
2. Place overrides in `/etc` rather than altering the immutable `/usr` image.
3. Confirm the Pocket 6 DMIC route from its Android/vendor audio configuration
   or device-specific kernel data.
4. Restart only the user audio services and confirm one stable source appears.
5. Ask the owner before recording a short test sample.
6. Verify speaker, headphones, headset mic, suspend/resume, and browser input;
   then remove the override if any regression occurs.

No audio configuration or recording was performed in this baseline.

## Graphics, display, and controls

- Vulkan selects the hardware `Turnip Adreno (TM) 740` device with Mesa
  26.2.2. A software llvmpipe device is also present as a fallback.
- The internal touchscreen is detected and associated with the internal
  display. Current Armada release notes state that RP6 touch sampling was
  raised from roughly 28 Hz to 119 Hz.
- The integrated controller appears as `AYN Odin2 Gamepad` with joystick,
  force-feedback, and InputPlumber integration. Current release notes state
  250 Hz reporting for the relevant RSInput controllers.
- Hardware haptics, power key, volume/GPIO keys, headset jack detection, and a
  DisplayPort connector are represented to Linux.
- The managed Gamescope session logs that `CAP_SYS_NICE` is unavailable and
  that regular-priority queues/threads are used. This is worth benchmarking,
  but the warning alone does not establish a user-visible performance fault.

OpenGL was not queried successfully over SSH because the remote shell did not
inherit the active desktop display environment; Vulkan hardware acceleration
was independently verified.

## Network, power, and suspend

- Wi-Fi was connected and SSH key authentication worked.
- Bluetooth was powered and offered audio/input roles.
- The battery was charging at 67% during inspection.
- Both `s2idle` and `deep` are exposed; `s2idle` was the selected mode.
- No suspend/resume or battery-drain test was run, so upstream improvements do
  not count as a local result yet.
- USB-C power and DisplayPort devices are exposed. External-display output was
  not physically tested.
- The USB controller supports device mode and Linux ConfigFS NCM. A
  runtime-only NCM gadget was enabled with the tracked helper; Windows loaded
  its native `UsbNcm Host Device` driver and assigned a link-local address.
  TCP/22 and a checksum-matched SCP copy to Armada at `169.254.77.1` were
  verified. This is SSH/SFTP over USB networking, not MTP or ADB.

SSH is enabled for this installation and the `armada` account has a password
set. Whether password authentication is enabled in the effective daemon config
could not be checked without administrator access. Because upstream images
have historically shipped known credentials, changing the account password
and preferring keys should be treated as a security follow-up.

## Installed applications and extension mechanisms

### Present now

- ARM64 Steam supplied by Armada, not as a normal Fedora RPM
- Heroic Games Launcher 2.22.2 for Epic/GOG workflows
- Firefox 155
- Bazaar graphical app store
- KDE Plasma desktop and Plasma Mobile
- Podman 5.8.4 and Distrobox 1.8.2.5
- Waydroid 1.6.3
- Armada Control/Decky integration and Armada Store
- FEX x86 translation, Gamescope, MangoHud, and Proton integration

### Current state and limitations

- No Flatpak applications were installed.
- Distrobox has no containers yet.
- Waydroid is installed but not initialized.
- No LibreOffice, Chromium, or native mail client was found.
- No Linux emulator or ES-DE installation was found. The installed `dolphin`
  RPM is KDE's file manager, not the Dolphin emulator.
- The newer standalone Armada Tools command/desktop app described in current
  release notes was not present in this deployment, although the older Armada
  update/control helpers are present.

For work use, native ARM64 Fedora packages, Flatpak/Bazaar applications, and
rootless Distrobox containers offer a broad software base. FEX can run some
x86 Linux software, and Waydroid can provide Android apps, but neither should
be assumed compatible with conferencing, DRM, camera, microphone, or corporate
security software until tested.

## Emulation and ES-DE on Armada

ES-DE is not installed yet. Official Armada documentation says to install it
from Armada Store under Applications. That installer creates custom emulator
and system maps under:

```text
/var/home/armada/ES-DE/custom_systems/
```

This is attractive for the owner's library because ES-DE can:

- group GTA titles from different platforms into one custom collection;
- retain normal system views while adding Favorites, Last Played, All Games,
  and arbitrary custom collections;
- hide games and systems from normal browsing without deleting ROMs;
- scrape metadata, covers, screenshots, videos, and manuals;
- edit per-game metadata and select alternate emulators;
- download themes, use variants/color schemes/layouts, or load a custom XML
  theme;
- launch native Linux games and applications in addition to emulators.

ES-DE remains only the frontend. RetroArch and standalone emulators still do
the actual emulation. Armada Store can install supported emulator builds and
add them to Steam, but Armada's ES-DE documentation currently says the setup
is for early adopters and manual configuration is still required.

The official ES-DE project currently offers the Linux AArch64 AppImage as
open-source software free to download and use. The Android release is paid and
partially closed source. This makes Linux the better environment for deep
customization and experimentation, but only if Armada's OS-level daily-use
issues are acceptable.

## Android versus Armada for this device

| Concern | Stock Android | Armada Linux now | Likely Linux path |
| --- | --- | --- | --- |
| Power-on to games | Owner reports only seconds | ~46 s to Steam UI plus firmware time | Investigate boot-image sync; SD remains a limit |
| Power-on to work | Android home immediately | Steam first, then manual desktop switch | Make Plasma the persistent default |
| Built-in microphone | Owner reports working | ALSA hardware exists; no PipeWire source | Adapt/test PR #432 routing for RP6 |
| Retro emulation | Proven RetroArch/PCEE2 setup | Not installed/configured yet | Armada Store emulators + ES-DE |
| Library presentation | RetroArch playlists are limited | ES-DE available, not installed | Free, highly themeable custom collections |
| Steam/PC games | Android alternatives vary | Native Armada focus: Steam/FEX/Proton | Keep per-game compatibility expectations |
| Epic/GOG | Android setup-dependent | Heroic installed | Already available |
| General applications | Broad Android ecosystem | Firefox plus Fedora/Flatpak/containers | Install/test actual work app set |
| Android-only apps | Native | Waydroid installed, not initialized | Compatibility and hardware access uncertain |
| Tinkering depth | App/sandbox limits unless rooted | Open Linux userspace; immutable base | `/etc`, home, containers, and open-source tools |
| Reliability | Current daily default | Beta/prototype distribution | Keep Android dual boot and rollback paths |

## Recommended decision gates

Do not decide from feature lists alone. Armada should replace Android as the
primary boot only after all of these are true:

1. Desktop-first boot is applied and survives two reboots plus an OS update.
2. The built-in microphone appears as a stable PipeWire source and works in
   Firefox or the actual communications app, including after suspend.
3. ES-DE launches a representative set: one RetroArch title, PS2 Vice City,
   and one game using a standalone emulator.
4. The cross-platform GTA collection, chosen theme, scraping, and controller
   navigation feel good on the 6-inch display.
5. Sleep/wake and battery drain are acceptable over a real idle period.
6. The required work applications run, scale correctly, and accept controller,
   touch, keyboard, audio, and external-display input as applicable.
7. The owner considers the remaining boot delay acceptable.

Until then, Android remains the dependable fast-start environment and Armada
remains a powerful experimental/work candidate. There is no need to purchase
Android ES-DE before completing this Linux trial unless the Android library UI
is needed immediately.

## Inspection note

During package inventory, one intended read-only shell query was misparsed and
invoked the already-installed Steam client. Steam detected and installed a
pending approximately 294 MB public-beta client update, completed it
successfully at 18:51, and shut down normally. A stray Gamescope process created
by the same command was terminated after its exact process tree was verified.
No OS image update, Fedora package installation, boot change, or audio change
was made. This unintended Steam client update is recorded here so the baseline
remains auditable.

## Trial changes after the baseline

Later on 2026-10-14, after the owner approved the proposed Linux trial, the
following reversible user-space changes were applied:

- Installed ES-DE 3.5.0 ARM64 at `~/Applications/ES-DE.AppImage` from the
  official GitLab release. Observed SHA-256:
  `b6d34657842db89628d5bc42ed465b605108b45cb1d16b15332d6c9f60136a4b`.
- Installed official ARMSX2 nightly-20261011 for ARM64 4K-page systems at
  `~/Applications/ARMSX2.AppImage`; its SHA-256 matched the published digest
  `850124004329088c32df6e59c5f44133df7e1d6aeeb95cd08e792a756d12a799`.
- Added desktop entries. ARMSX2's entry explicitly selects Wayland because the
  inherited `QT_QPA_PLATFORM=xcb,wayland` value is invalid for this AppImage.
- Installed Armada's ES-DE `es_find_rules.xml` and `es_systems.xml`, pinned to
  upstream commit `f1e136a24ceff4ba1817dfb71613842e764558ee`.
- Installed RetroArch 1.22.2 as a user Flatpak and configured the Linux ARM64
  Libretro core updater URL. The install pulled its user-scoped KDE runtime and
  graphics extensions.
- Initially created only an empty `~/ROMs/ps2` directory. The later approved
  frontend test copied 13 Game Boy images and one image each for Game Boy
  Color, NES, SNES, Mega Drive, GBA, N64, and PSP, plus one complete
  PlayStation CUE/BIN disc set; no broader ROM library, BIOS set, or account
  data was copied.
- Tested a user PipeWire fragment exposing `hw:0,2` as
  `alsa_input.platform-sound.rp6_internal_mic` with the upstream Odin 2
  `SWR_MIC7`/`DMIC3` route. The source opened but supplied zero samples; direct
  ALSA capture failed with `pcm_read: Input/output error`, including with a
  hardware-valid 1920-frame period while PipeWire was stopped. The running
  kernel was confirmed to load the RP6-specific ADSP firmware. The experiment
  was rolled back, baseline mixer values were restored, and both normal
  playback sinks plus PipeWire, PipeWire-Pulse, and WirePlumber remain healthy.
- Copied reproducible apply/rollback helpers to
  `~/retroid-pocket-tools`; tracked copies live under `scripts/armada/` in this
  workspace.
- Added `rp6-usb-transfer.sh`, which creates only a runtime USB NCM gadget on
  `a600000.usb`, assigns `169.254.77.1/16`, and provides exact disable/partial-
  failure rollback. Windows enumerated it at 426 Mbps and assigned
  `169.254.216.90/16`; wired SSH succeeded and a test SCP file matched SHA-256
  at both ends. No forwarding, NAT, persistent service, MTP, or ADB was added.

On 2026-10-15, the complete workspace ROM source was synchronized through that
USB NCM link. The Windows-side `sync-roms-over-usb.ps1` helper matched content
before names, reused the 23 previously copied test files, assigned their source
library names, and transferred the remainder by SFTP. A USB re-enumeration
interrupted the first long session after about 30 GiB; completed files remained
valid, and the one 429,977,600-byte partial file was moved to a recoverable
`~/retroid-pocket-backups/rom-sync-interrupted-*` directory. The hardened
resume used at most 2 GiB per session and atomic temporary-name/rename commits.
Final verification matched all 208 source files and 47,687,685,292 bytes by
relative path, size, and SHA-256, with no extra active-library files. The PS2
Vice City image is now named
`Grand Theft Auto - Vice City (USA) (v3.00).iso`, not a trial filename. Armada
had 109 GiB free afterward, and ES-DE was not running during the migration.

Also on 2026-10-15, the owner verified a custom ES-DE 3.5.0 collection-only
build and made it the normal desktop launcher. Its home carousel exposes only
the six discrete custom collections GTA Games, Racing Games, Pinball Games,
Zelda, Gargoyles Quest, and Sonstiges; source platform systems stay loaded
internally for launching, scraping, metadata, and collection editing. The
artifact is `~/Applications/ES-DE-collections-only.AppImage`, observed SHA-256
`0382e065a5b205eeee034252f41298f2b9e11220ed9d02eb74a19857354a3ed1`.
The official AppImage remains alongside it as the rollback copy. The launcher
change is backed up under
`~/retroid-pocket-backups/esde-launcher-20261015-021047+0300`, and the applied
collection configuration under
`~/retroid-pocket-backups/esde-collections-20261015-020807+0300`.

The classifier ultimately produced 175 visible logical entries: 6 GTA, 10 racing,
8 pinball, 0 Zelda, 3 Gargoyles Quest, and 148 Sonstiges. The expected Minish Cap image
was absent from both the Windows source and Armada destination, so the empty
Zelda collection is a missing-library item rather than a matching defect.
The first anonymous English metadata/artwork scrape subsequently completed.
ES-DE reported 198 successful and 10 skipped entries out of 208 processed.
Read-only verification found 198 descriptions, 193 ratings, and 694 downloaded
media files: 173 covers, 173 marquees, 174 screenshots, and 174 miximages,
totaling 282,282,762 bytes. A targeted clean-name retry resolved seven of the
ten. Dustline was manually identified as the owner's GBA racing homebrew and
added to Racing with its local-project metadata and art. The standalone
Dustline Engine Lab development ROM is also visible in Racing, uses a screenshot
from the local project, and remains excluded from multi-scraping. The remaining
SNES Prince of Persia entry received manually verified metadata and media.
Final verification found descriptions for all 208 entries, 200 ratings, and 730
media files totaling 301,998,289 bytes. Free space remained 108 GiB.

On 2026-10-15 a later reconciliation superseded those library totals. The
Windows `ROMs` staging tree was treated as the source of truth and compared by
relative path, size, and SHA-256 against Armada and the old Lakka backup. Six
missing PlayStation files (plus the interrupted remainder of a seventh) were
transferred over the temporary wired USB-NCM link; the interrupted partial was
moved into the recoverable backup `rom-sync-partials-20261015-144732`. A full
post-transfer verification matched all 452 files / 61,861,884,551 bytes and
found no extra destination files or active partials. Alternate CIMA and Legacy
of Goku II dumps and the raw DOS Tyrian and Windows Cave Story trees remain
intentional exclusions because the selected combined/portable editions are
already present.

This describes the 2026-10-15 reconciliation only. On 2026-10-17 the owner
reported that the canonical full collection had been moved to `D:\ROMS` to free
space beside the repository. The repository-local `ROMs\_inbox` is now intake
only, and Armada is a curated deployment subset rather than the library of
record. The verified device totals above remain a dated device snapshot; they
must not be used to prune the canonical Windows collection.

The collection generator was expanded from six mutually exclusive collections
to 21 overlapping genre and series collections. It classifies all 203 logical
launch entries into 394 memberships: GTA Games 6, Zelda 5, Gargoyles Quest 3,
Action 63, Action RPG 36, Adventure 41, RPG 61, Tactical RPG 3, Strategy 8,
Shooter 30, Shoot 'em Up 15, Platformer 60, Beat 'em Up 7, Fighting 2, Racing
11, Sports 6, Pinball 8, Puzzle 21, Rhythm 3, Simulation 3, and Party & Casual
2. The final collection rollback is
`esde-collections-20261015-153130+0300`.

A metadata-only ScreenScraper pass processed the 34 launch/support entries that
still lacked metadata, reporting 29 successful and five skipped. Cave Story and
OpenTyrian were completed locally by extracting their embedded PBP art and
adding concise metadata; the helper also preserves the existing Dustline,
Engine Lab, and SNES Prince of Persia exceptions. Final verification found 203
of 203 logical entries with descriptions and genres, 842 media files totaling
350,610,509 bytes, and nine entries without optional ratings. The manual
metadata rollback is `esde-manual-metadata-20261015-153115+0300`; free space was
101,395,955,712 bytes (about 94.4 GiB).

Later on 2026-10-15, custom collection ordering was changed to favorites first
with alphabetical ordering inside both the favorite and non-favorite groups.
The list reorders when X toggles the favorite state. The pre-change rollback is
`esde-collections-20261015-160554+0300`.
The service-driven restart used for this change made the custom build dump core
while stopping; its next launch was healthy, the controller and settings
validated, and no configuration or library data was lost. Prefer exiting ES-DE
through its UI before future configuration changes.

On 2026-10-15 the custom build gained a transient global title filter on R3.
It applies across all custom collections, hides categories without matches in
the carousel, keeps an already-open category in place if it becomes empty, and
uses an explicit global zero-results view instead of jumping to another
category. Matching normalizes case, punctuation, and accents and ANDs tokens in
any order. L3 remains random selection. The then-active search build SHA-256 was
`dc4bd60a4d2b6dae9018d43c96265394c264273ebd9f27ac4bd450b72c76dbde`;
the previous `0382e065...` artifact is recoverable under
`~/retroid-pocket-backups/esde-global-search-20261015-165609+0300`. The build,
startup, Xbox controller detection, a matching Zelda query, a global miss, and
query clearing were checked remotely. The first search build initialized overlay
text before the display and reduced all menu fonts to ES-DE's three-pixel
minimum. The corrected build initializes it during preload; a fresh startup and
automated search/apply/clear followed by Start and Select menu open/close produced
zero font-size warnings. The owner subsequently verified R3 search and normal
menu sizing with the physical controls.

Later on 2026-10-15, 12 locally installed Steam games were imported into the
same collection-only interface. Seven support components (Steam runtimes,
FEX/Proton, and redistributables) were excluded. The import copied only
Steam-generated Linux desktop shortcuts, downloaded English public Store
metadata and gameplay screenshots, and reused Steam's local 600x900 covers;
no game payload or account/cloud-library data was copied or inventoried. GRID
(app 12750) is delisted and uses an explicit metadata fallback plus cached
artwork. `import-steam-esde.py status` verified 12 installed eligible games, 12
gamelist entries, and complete launchers, metadata, covers, and screenshots.
The collection generator then validated 215 logical entries and 437 memberships.
The owner verified that the Bastion pilot launches; from a cold state Steam
appeared after about 40 seconds and the game after another one to two minutes.
Rollbacks are `esde-steam-import-20261015-221749+0300` and
`esde-collections-20261015-221758+0300`.

On 2026-10-16, two additional USA/NTSC PlayStation 2 images passed full ISO
integrity checks and internal `SYSTEM.CNF` identification before import. A
third inbox image was byte-for-byte identical to the installed copy and was
not transferred twice. The USB synchronizer reused 57.61 GiB, transferred the
two new files (7.70 GiB) in atomic cable-only SFTP batches without retry, and
then verified all 454 Windows-source files / 70,134,952,583 bytes by relative
path, size, and SHA-256. Twelve Steam launchers plus four PSP support/save files
were preserved as intentional device-managed destination-only files. English
metadata, USA cover art, gameplay screenshots, and clear logos were installed
with `import-ps2-spider-man-batch.py`; its rollback is
`esde-ps2-spider-man-20261016-030225+0300`. The regenerated collections contain
217 logical entries and 443 memberships; rollback is
`esde-collections-20261016-030244+0300`. All 11 gamelists parsed before and
after the change, the PS2 gamelist contains seven entries, and ES-DE restarted
successfully. Launch/gameplay/controller verification of the two additions is
still pending.

Later that day the user-scoped ES-DE autostart preflight was changed to launch
`/usr/bin/steam -silent` asynchronously before ES-DE. The deployed session
showed the warmed Steam client and ES-DE active together, while the ES-DE window
remained the visible frontend. This keeps the original Steam-generated
launchers and provider ownership intact; game-exit focus behavior remains for
owner verification. The owner then confirmed that exiting returned directly to
ES-DE and that only an acceptable download popup appeared.

Because the stock Steam system uses `%RUNINBACKGROUND%`, ES-DE became responsive
again while Steam was still preparing the first title and allowed another game
to launch. A custom `steam` system entry was installed on 2026-10-15 to call
`launch-steam-game.sh` in the foreground. The wrapper locks concurrent launches
and waits on Steam's tracked-process lifecycle through game exit. ES-DE loaded
the override and all 11 non-empty gamelists without warnings; owner end-to-end
verification of the guard is pending. Rollbacks are
`esde-steam-launch-guard-20261015-230606+0300` and
`pre-steam-launch-guard-20261015-230518+0300`.

The first guarded Wall World 2 run stayed the sole tracked Steam app through
exit, but its game window retained decorations and left Plasma's bottom panel
visible over ES-DE's black launch surface. The launch wrapper was extended to
load a temporary KWin script. Its first generic-window version failed to match
the Proton window; live inspection of the reported black screen found Wall
World 2 running in a valid 1920x1080 Xwayland window behind active, suspended
ES-DE. The corrected script matches only `steam_app_*`, activates it, removes
the decoration, sizes it to the output, and keeps it above the panel. KWin then
reported the game active with zero frame extents and above/stays-on-top state.
Owner visual confirmation and a clean relaunch are pending. The prior wrapper
is backed up under
`esde-steam-fullscreen-20261015-231505+0300`.

Before the pilot collection write, the active GBA gamelist was discovered at
zero bytes. Disk space was healthy and no other gamelist was empty. The empty
file was preserved under `gba-gamelist-zero-20261015-221300+0300`, then restored
from the latest verified `esde-manual-metadata-20261015-153115+0300` copy.
Classification validation passed before ES-DE restarted. A complete gamelist
backup at `pre-steam-bulk-20261015-222000+0300` was made before the bulk import.

The original 2026-10-15 visual-grid deployment added a custom `rp6Grid` variant
based on the built-in Linear theme. The owner verified its 5x2 grid, 10-item
paging, and edge-based row navigation. Later that day the same variant was
changed to a horizontal five-cover game carousel. The selected middle cover is
largest, with symmetric scale falloff toward both sides. Left/Right moves one;
Up/Down and L1/R1 move five. Quick system selection remains disabled because
its earlier handler otherwise consumes L1/R1; B returns to the collection
carousel. The new AppImage SHA-256 is
`713b1dd6a15abe5db93a06b3790a639596e0c41d0f4b54d249df313715286201`.
ES-DE loaded the revised theme, 11 non-empty gamelists, and the Xbox controller
without logged errors or warnings. Owner visual/navigation verification is
pending. The immediate pre-change rollbacks are
`~/retroid-pocket-backups/esde-carousel-steam-silent-20261015-224819+0300` and
`~/retroid-pocket-backups/esde-rp6-grid-20261015-224959+0300`; the older grid
rollbacks remain under `esde-grid-row-nav-20261015-033502+0300` and
`esde-rp6-grid-20261015-033504+0300`.

The desktop-first systemd override subsequently received administrator
authorization. The enabled service now resolves to `default-desktop`, and the
live session is KDE on Wayland. The owner verified one normal reboot on
2026-10-15; a second reboot and an OS-update check remain outstanding.

On 2026-10-15, a user-scoped KDE autostart link was enabled for the existing
`armada-es-de.desktop` launcher. This preserves KDE as the real session, opens
whichever ES-DE AppImage the launcher currently selects after login, and leaves
the desktop available when ES-DE exits. The first reboot reached the custom
collection-only launcher, but no local controls or shutdown menu responded.
ES-DE's boot log showed only a keyboard because Armada's unsaved controller
preference chose `deck-uhid`, which exposed no SDL/evdev gamepad in KDE. A
graceful remote reboot recovered KDE, and autostart was disabled over SSH.
Repeated KWin DRM atomic-commit warnings also occurred during a later
owner-observed responsive session, so they were not the apparent cause. A
controlled nonpersistent switch to Armada's supported `xbox-series` target
restored virtual `js1`; the owner verified ES-DE navigation and A/B plus a
RetroArch game's controls, Select+X menu, Select+Start exit, and return to
ES-DE. Armada's system-wide controller tool required an interactive
administrator password, so `/etc/armada/controller.conf` remains absent. The
owner approved a user-scoped replacement:
`~/retroid-pocket-tools/es-de-desktop-autostart-launch.sh` selects
`xbox-series` through InputPlumber, waits for virtual `js1`, and then executes
the AppImage selected by `armada-es-de.desktop`; failure leaves KDE available.
A 2026-10-15 reboot confirmed the wrapper, `js1`, and ES-DE's fresh controller
detection; the owner then verified that the rebooted launcher was fully
responsive. The
previous helper and legacy autostart link are backed up under
`~/retroid-pocket-backups/controller-autostart-20261015-041827`.

ES-DE completed first startup with hardware OpenGL on the FD740 at
1920x1080/120 Hz, detected the speaker and headphone playback devices, and
loaded the custom Armada rules. Its initial empty-library screen saw only a
keyboard and could not be controlled with the integrated gamepad. The later
diagnosis confirmed InputPlumber's virtual `Microsoft X-Box One Elite 2 pad`.
ES-DE then detected it and loaded 13 Game Boy titles.

RetroArch initially lacked the `gambatte_libretro.so` core. The official ARM64
core was installed in the user Flatpak configuration with observed SHA-256
`d057daf9c37ac208eca865b8a9172c6808aa5d5ca749071318945681ca0e5e1e`.
RetroArch's udev backend enumerates the usable virtual pad as `Pad #0`, despite
the host exposing it as `js1`. With player 1 on index 0 and fullscreen enabled,
a Game Boy title launched successfully. D-pad, analogue and face-button input,
the Select+X menu shortcut, Select+Start exit, save/load state persistence, and
return to ES-DE were owner-verified for Game Boy and Game Boy Color. The
pre-change RetroArch configuration is backed up as
`retroarch.cfg.before-rp6-controller-trial-20261014`. ES-DE's installed ARM64
mapping selects Mesen for NES. Its official ARM64 core was installed with
observed SHA-256
`6420080d84c00bc43c1122deb9241fa3c4412bcaaeeb0d8b8067881e8f46990d`, and
its end-to-end launch workflow was owner-verified. ES-DE selects current
Snes9x for SNES. Its official ARM64 core was installed with observed SHA-256
`c8ce1ec5d5c15f238e4cc0e4bf154b6e2937b8b8fd1f498c4376cd81929630c6`, and
its workflow was owner-verified. ES-DE selects Genesis Plus GX for Mega Drive.
Its official ARM64 core was installed with observed SHA-256
`8ad707aa0ca623f1864a687cf578091dac38a5c0d1ab59ef37893516e1000221`, and its
end-to-end workflow was owner-verified. RetroArch player 1 was subsequently set
to analogue-to-D-pad mode 1 so the left stick duplicates D-pad input; the owner
verified both controls. ES-DE selects mGBA for GBA. Its official ARM64 core was
installed with observed SHA-256
`b69b752ded6abc1f314fb8a88ccad9c1a7e721a1d65bb704418c38de03a24f52`, and its
workflow was owner-verified. ES-DE selects ParaLLEl N64 for Nintendo 64. Its
official ARM64 core was installed with observed SHA-256
`f264bc74b849f36be9f9a03ab42c2dd29477feb59021e5598a68fb176f13674b`, and its
workflow was owner-verified. ES-DE selects Beetle PSX for PlayStation. Its
official ARM64 core was installed with observed SHA-256
`e32de6cee941b0e1dfdfe75ff3206bf5f487be4ca6eb90415087260bc5481a1f`. One
104315981-byte CUE/BIN set was copied and its descriptor has no missing
references. No PlayStation BIOS is present; the test relies on Beetle PSX's
OpenBIOS fallback and cannot establish full-library compatibility. It launched
and was playable; menu/state/exit handling worked. The selected game did not
offer a native save opportunity during the test, so memory-card persistence is
deferred rather than failed. ES-DE selects PPSSPP for PSP. Its official ARM64
core was installed with observed SHA-256
`ccf7a830d094809266aa934561c307b9bf85d3c38e4d0aa4457056a8ff5cabc2`.
The required Libretro PPSSPP system-file archive was installed with observed
SHA-256
`38989dc32a83afcb962c47de29c962477c4835169bb31989041d336e94de2177`;
its `ppge_atlas.zim` matches the upstream-declared MD5. One 138477568-byte PSP
ISO was copied and byte/hash verified for the next end-to-end test. No PSP BIOS
is needed or present. The first launch remained black but accepted the normal
exit hotkey. The core loaded and generated its options file, the ISO contains
the expected PSP boot files, and KWin logged repeated atomic-commit failures
during the OpenGL run. A backed-up, PPSSPP-only Vulkan override was applied for
the next test without changing other cores' renderer. Vulkan produced the same
fully black result. The 138477568-byte minimalist ISO was moved to
`~/retroid-pocket-backups/psp` and retained. A conventional 1179385856-byte
retail ISO with the expected PSP boot structure replaced it at the generic test
path; its verified SHA-256 is
`009e461c6627df73e67940ea07aedc39dc82bbfdcffb0932e698a499b69c38ad`.
The replacement launched and rendered correctly under the retained PPSSPP-only
Vulkan setting, proving that the first ISO was a flawed test selection rather
than a missing core or general rendering failure. Temporary verbose logging was
removed. PSP controls, RetroArch menu access, save/load state, clean exit, and
return to ES-DE were then owner-verified.

ARMSX2 reports version 2.8.3-102-g0076b5c389 and initialized its data root at
`~/.config/ARMSX2`. A validated owner-provided USA v1.60 PS2 BIOS was copied to
its private BIOS directory with mode 0600; neither the BIOS nor its filename is
tracked in this repository. `PCSX2.ini` is backed up before the trial mappings.
InputPlumber's SDL controller 0 is mapped as a DualShock 2, with Select+X for
the pause menu, Select+Start to exit, Select+R1 to save state, and Select+L1 to
load state. A user-scoped wrapper adds ARMSX2's batch/fullscreen flags. One
4698767360-byte PS2 ISO was copied and byte/hash verified. Its launch,
graphics/audio, all mapped controls, pause menu, save/load state, clean exit,
and return to ES-DE were then owner-verified.

On 2026-10-16 an isolated official ARM64 RPCS3 AppImage trial was added without
changing the immutable OS. RPCS3
v0.0.43-20311-17543d27 installed Sony firmware 4.93 into its portable home and
booted the verified Terraria BLUS31537 disc through Vulkan on the Turnip Adreno
740. The first controller profile used an incorrect SDL device name; the next
matched the live controller but used obsolete Xbox face-button labels. The
working profile selects `Xbox Series X Controller 1` and maps the four PS3 face
buttons to RPCS3's current positional names `West`, `South`, `East`, and
`North`. The owner verified directional input and face-button acceptance of
Terraria's license agreement.

Later that day the verified image was moved from the trial directory to
`~/ROMs/ps3/Terraria.iso`, and a reversible ES-DE integration was applied. The
foreground wrapper, PS3 system definition, one-game gamelist, authentic disc
logo, custom cover/screenshot, and Action/Adventure collection memberships all
passed static checks. The complete pre-change frontend backup is
`esde-rpcs3-20261016-040723+0300`; collection regeneration has its own
`esde-collections-20261016-040725+0300` backup. The controller profile maps the
PS button to both Guide and the Select+Start chord. ES-DE started cleanly with
the new definition and detected the Xbox Series virtual controller. Its first
post-integration start exposed a fullscreen surface before input initialization
and appeared frozen; the log later showed a 212.299-second startup, with the
controller added only five seconds before `Finished loading theme`. After that
event, the owner verified frontend launch, in-game buttons, clean exit, and
return to ES-DE. RPCS3 was no longer running afterward while ES-DE remained
active. Gameplay duration, performance, and saves remain pending.

On 2026-10-16 Skyrim BLUS30778 v1.00 was then added through the same foreground
PS3 path. Its 8,681,881,600-byte image was copied over USB under a `.part` name,
matched SHA-256 `dffa9003a8e4c4000b77ecc421e63854d67b526828006c6d06c23754522e9fa6`,
and only then moved to `~/ROMs/ps3/Skyrim.iso`. Disc PARAM.SFO requires firmware
3.72 and identifies the bootable US retail title. The current RPCS3 export marks
BLUS30778 Ingame and recommends `Write Color Buffers: true`; that override is
isolated to the title. Metadata, retail cover, disc-native emblem/background,
and Action/Action RPG/Adventure/RPG memberships passed static checks. Rollbacks
are `esde-rpcs3-skyrim-20261016-043300+0300` and
`esde-collections-20261016-043408+0300`; neither contains a disc image. ES-DE
restarted to its readiness marker in 6.303 seconds. The first v1.00 boot spent
roughly eight minutes compiling, then remained black with no RSX submissions;
six SPU workers stayed busy without meaningful I/O, so the process was stopped.
Sony's cumulative v1.09 package (113,988,368 bytes) was then authenticated from
the title manifest and matched RPCS3's official update database by size, SHA-1,
and MD5 before installation. The installed PARAM.SFO reports BLUS30778 version
01.09, category GD, and required firmware 04.0000. It lives separately under
RPCS3's portable `dev_hdd0/game/BLUS30778` directory and can be removed without
altering the disc image. The first v1.09 boot created a distinct executable
cache but then reproduced the same failure. After cache writes stopped, six SPU
threads remained near 100%, the progress thread slept with a full bar, process
I/O showed no storage activity, and no graphics were submitted. RPCS3 ignored
TERM and required KILL; ES-DE remained running. This rules out the missing title
update as the cause, while runtime verification remains pending.

On 2026-10-16 an isolated ARMv9 workaround trial rebuilt only Skyrim v1.09
with RPCS3's title-specific `Use LLVM CPU` set first to `cortex-x1` and then to
`cortex-a55`. Each target completed 190 title PPU objects and approximately
59,500 SPU blocks, but both then reproduced six saturated emulation cores, no
new RSX work, and no meaningful I/O. Each stalled process ignored TERM and
required KILL; ES-DE remained active. The original `Write Color Buffers`-only
config and cortex-x3 cache were restored, and all trial caches/logs were
preserved under `rpcs3-skyrim-cortex-x1-20261016-174853+0300`. See
`rpcs3-skyrim-llvm-cpu-trial-2026-10-16.md`.

A 2026-10-16 official-source screen found direct RPCS3 Linux ARM64 gameplay
evidence for God of War HD/Collection, Catherine, Naruto: Ultimate Ninja Storm,
OutRun Online Arcade, Hatsune Miku: Project DIVA F, and Drakengard 3. All six
were still `Playable` in RPCS3's platform-neutral live database. They are
higher-confidence native Armada candidates but remain unverified on this
Pocket 6. Catherine is the preferred next confidence trial if a lawful dump is
available; see `rpcs3-linux-arm64-compatibility-screen-2026-10-16.md`.

The initial microphone level test was negative: the Odin 2 route did not
produce samples on this RP6 installation and was removed. Stock Android was
then inspected over ADB. A live Sound Recorder
session selected the bottom built-in mic and the HAL logged `handset-mic`; the
active QRD mixer file expands that path to `SWR_MIC10`, `DMIC6`, and `DMIC7`
through DEC0. A separate speaker/back path uses `SWR_MIC6` with DMIC2/DMIC3.
No test recording was retained.

On 2026-10-15 that next test was completed after a fresh Linux mixer/UCM
backup. The translated handset route explicitly selects `TX DEC0 MUX =
SWR_MIC`, selects `SWR_MIC10`, and enables Linux's separate DMIC6/DMIC7 port
and mixer gates. Short whole-capture statistics initially appeared positive,
but longer tests that separately inspected the final second disproved that
interpretation: direct ALSA, PipeWire, and Firefox all receive the same fixed
startup transient and then zeros. Disabling mmap and omitting the DMIC7 port
did not change it.

A follow-up source audit found that Android's logical `SWRM_TX3_CH3` name
cannot be equated directly with Linux's SoundWire master-port number. The live
`<2 2 3 4>` mapping is consistent with the Linux binding and common upstream
WCD938x designs, so the proposed DTB change is shelved. Linux uses zero-based
DMIC port controls but one-based DAPM mixer names. A subsequent nine-variant
DMIC6/7 port and DMIC6/7/8 mixer matrix reproduced the same fixed first-second
transient followed by five zero-only seconds in every case, ruling out that
translation gap. The experimental source and service remain removed, baseline
controls are restored, and no capture was retained. On 2026-10-16 a separate
read-only, no-audio root collection captured the complete requested DAPM text
set without errors. It confirms that the WCD938x DMIC widgets and the static
`TX_AIF1 -> TX_CODEC_DMA_TX_3 -> MultiMedia3` backend exist. An upstream Armada
report was submitted on 2026-10-16 as
[issue #738](https://github.com/armada-os/armada/issues/738); the sanitized
diagnostic archive is retained locally if maintainers request it. See
`rp6-microphone-2026-10-15.md`. PlayStation native memory-card persistence is
also deferred.

On 2026-10-25 Bluetooth-headphone routing was inspected on the live Fedora 44
Armada session. The paired JLab headset remained connected with its A2DP profile
active, but PipeWire's configured default was the built-in speaker; newly
created ES-DE and RetroArch streams therefore both attached to the speaker.
Making the Bluetooth sink the real default and moving both streams switched the
running game immediately, without a disconnect or profile change. A reversible
ES-DE Settings utility now starts `rp6-bluetooth-headphones.service`, connects
the privately configured paired device, enforces A2DP/default routing, retries
temporary loss, and restores the prior sink on toggle-off. Its clean stop,
disconnect, delayed reconnect, A2DP profile, global-default selection, and fresh
ES-DE stream routing were verified. Owner verification of the new Settings tile
itself remains pending. The installation rollback is
`esde-bluetooth-apply-20261025-221405+0200`.

## Sources revalidated on 2026-10-14

- [Armada overview and architecture](https://armadaos.dev/)
- [Armada ES-DE guide](https://armadaos.dev/emulation/es-de/)
- [Armada Store guide](https://armadaos.dev/using-armada/armada-store/)
- [Armada Desktop Mode guide](https://armadaos.dev/using-armada/desktop-mode/)
- [Armada current known issues](https://armadaos.dev/troubleshooting/known-issues/)
- [Armada releases](https://github.com/armada-os/armada/releases)
- [Open microphone routing PR #432](https://github.com/armada-os/armada/pull/432)
- [Libretro PPSSPP core documentation](https://docs.libretro.com/library/ppsspp/)
- [Libretro PPSSPP system files](https://buildbot.libretro.com/assets/system/)
- [Draft desktop Steam startup PR #237](https://github.com/armada-os/armada/pull/237)
- [ES-DE official downloads and platform licensing](https://es-de.org/)
- [ES-DE user guide](https://gitlab.com/es-de/emulationstation-de/-/blob/master/USERGUIDE.md)
- [Linux USB gadget ConfigFS documentation](https://docs.kernel.org/usb/gadget_configfs.html)
- [Microsoft USB NCM connection guidance](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/factoryos/connect-using-usb-ncm?view=windows-11)
