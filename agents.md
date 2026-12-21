# Retroid Pocket workspace instructions

## Purpose

This repository is the durable notebook and automation workspace for the owner's
Retroid Pocket 6. Optimize for careful, reversible tinkering across both the
stock Android installation and the Armada Linux installation.

## Known system context

- December 21, 2026 on Armada. The later profile deployment added Beetle
  PSX HW, bsnes and Mesen 2 to the eight updated cores. Preserve PSX and
  NES command ordering in the custom systems XML, the three SNES game
  overrides, per-core Vulkan, PS1 native art profiles and the four PS2
  scale overrides. The active PS1 saves are in Beetle PSX HW. Never
  repeat the initial card copy over newer progress. Check the profiles
  record before running an old installer or rebuilding ES-DE mappings.
  See `emulator-profiles-2026-12-21.md` and the private `emu-enhance-20261221`
  backups. The earlier eight-core update below predates these settings.

- On 2026-12-21 the RP6 received ARMSX2 3.0.4 and all eight Libretro
  Linux AArch64 cores from December 20, including PPSSPP assets. Keep
  Beetle PSX Skip BIOS enabled for this build with the built-in OpenBIOS.
  With the old value Harmful Park stayed black through 2050 frames.
  See `emulator-update-2026-12-21.md` for the tests and rollback. Preserve
  the private device and PC checkpoints `emu-update-20261221`. Prior
  gameplay and save-state results pertain to the older builds.

- Hardware: Retroid Pocket 6 (Qualcomm SM8550 / Snapdragon 8 Gen 2 family).
- Internal storage: stock Retroid Android installation.
- SD card: Armada, a Fedora bootc-based, SteamOS-like ARM64 distribution.
- Armada is connected to Steam, Epic, and GOG.
- Armada also provides a KDE/Fedora desktop intended for more general work.
- Android has RetroArch and a collection of emulator games.
- The owner dual-boots by choosing the relevant boot path; do not assume that
  Android and Armada are simultaneously reachable.
- The owner's canonical full ROM collection is now `D:\ROMS` on the Windows
  management PC. The repository-local `ROMs\_inbox` remains the intake area,
  not the library of record. Android and Armada each hold curated deployment
  subsets that may gain or lose games without changing whether those games are
  considered part of the full collection. This repository is the third layer:
  documentation and tooling only, with ROM payloads excluded by `.gitignore`.
- The Windows management laptop has RetroArch 1.22.2 at
  `C:\RetroArch-Win64`. On 2026-10-17 LRPS2 failed to start Shadow of the
  Colossus because `system\pcsx2\bios` was empty. The repository's ignored
  private USA v1.60 PS2 BIOS dump set was copied there locally (three files,
  no overwrite) and hash-verified, so no Retroid transfer was needed. A
  controlled 15-second launch then loaded the game executable, GameDB fixes,
  and GTX 1050 Ti GLCore renderer with no BIOS/content error. Gameplay and
  performance remain owner-unverified. Never commit or expose the BIOS files.
- The 2026-10-14 Armada inspection found an ALSA capture PCM but no PipeWire
  microphone source because the installed UCM profile defines no active
  capture device. A reversible test of PR #432's Odin 2 `SWR_MIC7`/`DMIC3`
  route produced zero samples and direct ALSA `EIO`; it was rolled back. Do not
  reapply or persist that route as a Pocket 6 fix. Stock Android subsequently
  confirmed the normal `handset-mic` route is `SWR_MIC10` with DMIC6/DMIC7 via
  DEC0; capture the corresponding Linux baseline controls before testing it.

The measured Linux baseline, boot timings, installed applications, and
Android/Armada comparison are in `armada-inventory-2026-10-14.md`. Treat that
file as a dated snapshot, not a substitute for rechecking state after updates.

After that baseline, the owner approved a Linux trial. User-scoped ES-DE,
ARMSX2, and RetroArch were installed. Desktop-first policy is applied. The
temporary PipeWire microphone source was tested and removed after failing to
deliver samples. See the "Trial changes after the baseline" section and
`scripts/armada/` before repeating, removing, or extending those changes.

The initial ES-DE empty-library input failure is resolved. InputPlumber exposes
the integrated controls as a virtual Xbox Elite pad, which ES-DE detects.
RetroArch's udev backend sees that usable virtual pad as index 0 even though the
host exposes it as `js1`. Fullscreen Game Boy, Game Boy Color, NES, SNES, Mega
Drive, GBA, and N64 launches, controls, menu, save/load, exit, and return to
ES-DE are owner-verified. PlayStation launch and gameplay also work through
Beetle PSX/OpenBIOS; its native memory-card test is deferred. The PPSSPP core,
required open assets, and one PSP image are staged. Its first OpenGL launch was
black but exited normally, so a reversible PPSSPP-only Vulkan override is ready
for retest. Vulkan also rendered black. The first minimalist PSP image is now
backed up outside the library, a conventional retail image is staged at the
same generic path, and that replacement launches and renders correctly under
the retained PPSSPP-only Vulkan override. Temporary logging was removed;
controls, menu, save/load state, exit, and return to ES-DE are owner-verified.
Select+X opens
RetroArch's menu and Select+Start exits.
ARMSX2 2.8.3 is configured with the owner's private USA v1.60 BIOS, the virtual
Xbox pad mapped as DualShock 2, a batch/fullscreen ES-DE wrapper, and one
hash-verified PS2 ISO. Launch, graphics/audio, controls, pause menu, save/load
state, exit, and return to ES-DE are owner-verified; do not expose or commit the
BIOS or disc image.
An isolated official ARM64 RPCS3 v0.0.43-20311-17543d27 trial now boots
Terraria BLUS31537 with Sony firmware 4.93 and Vulkan on Turnip. RPCS3's SDL 3
profile must select `Xbox Series X Controller 1` and use positional face-button
names `West`/`South`/`East`/`North`; Xbox letter names leave the face buttons
unbound. The owner verified directional input and accepting Terraria's license
screen with the corrected face-button mapping on 2026-10-16. The canonical
image is now `~/ROMs/ps3/Terraria.iso`; ES-DE launches it through the foreground
`launch-rpcs3-game.sh` wrapper and lists it in Action and Adventure. The RPCS3
PS button accepts either Guide or Select+Start. On 2026-10-16 the owner verified
launch from the frontend, in-game controls, a clean exit, and return to ES-DE.
Longer gameplay, performance, and saves remain unverified. The first frontend
start after integration displayed a window before initialization was complete;
the log recorded 212.299 seconds before controller setup/theme loading finished.
Do not diagnose frozen controls until `Finished loading theme` appears.
Skyrim BLUS30778 was added to the same PS3 system on 2026-10-16. Its
8,681,881,600-byte image is `~/ROMs/ps3/Skyrim.iso`; SHA-256 verification passed
after USB transfer. RPCS3's live database classifies this disc ID as Ingame and
supplies a title-specific `Write Color Buffers: true` override, installed at
`custom_configs/config_BLUS30778.yml`. It appears in Action, Action RPG,
Adventure, and RPG. The first v1.00 launch completed its long PPU compilation
but then remained black with no RSX submissions. Sony's cumulative v1.09 update
was subsequently authenticated, hash-verified against RPCS3's official update
database, and installed into the portable RPCS3 home. Its installed PARAM.SFO
reports BLUS30778 / 01.09. The first v1.09 boot built a distinct PPU/SPU cache,
then reproduced the same failure: six SPU threads stayed saturated after cache
writes stopped and no graphics were submitted. RPCS3 ignored TERM and required
KILL; ES-DE remained running. Graphics/audio, controls, performance, saves, and
clean in-emulator exit remain unverified.
An isolated 2026-10-16 ARMv9 workaround trial set title-specific
`Use LLVM CPU` to `cortex-x1` and then `cortex-a55`, rebuilding the v1.09 cache
for each. Both completed their PPU/SPU builds and reproduced the same six-core
saturation with no RSX work. The original `Write Color Buffers`-only config,
cortex-x3 cache, and active shared cache were restored. Do not repeat X1 or A55
as a Pocket 6 native-RPCS3 fix unless upstream behavior changes; see
`rpcs3-skyrim-llvm-cpu-trial-2026-10-16.md`.
On a later restored-config boot, Skyrim progressed much farther: the owner
confirmed its autosave warning, the game installed data for roughly two minutes,
then loaded trophies, opened the Bethesda logo video, started audio, and
submitted/compiled real RSX programs. At 5:20 Turnip returned
`VK_ERROR_DEVICE_LOST`; RPCS3 declared the Vulkan error unrecoverable and its
RSX thread died. With no later log, graphics, or write activity, the process was
stopped at the owner's prior instruction and again required KILL. ES-DE remained
running. Preserve the new caches/game data; see
`rpcs3-skyrim-rendering-boot-2026-10-16.md`.
An immediate unchanged retry reused the installed game data, reached the logo
and sustained active RSX/log/storage work for 10:03 without any Vulkan device
loss or wait timeout. RPCS3 then unloaded the ISO and followed its normal GUI
close path without a forced kill; ES-DE remained running. The first device loss
is therefore not deterministic. The owner watched the complete opening
cutscene, reached interactive gameplay, verified camera/look controls, and then
intentionally exited. Performance was somewhat choppy with intermittent music
stutter. Graphics had a frequent grey overlay pattern on objects, especially in
shade; a shadow-mask cause is only a hypothesis. Preserve the current
configuration, caches, and installed game data. Longer gameplay, later-area
performance, saves, and clean exit through RPCS3's game menu remain unverified.
A subsequent cache-warmed baseline continued stable gameplay for 10:19 with no
Vulkan fault; the grey, roughly uniform overlay remained confined to portions
of objects that should be shaded. An isolated title-specific Strict Rendering
Mode trial ran stably through 5:42 but produced no visible change, and heavy
invalid transform-register warnings returned during live scene rendering. The
setting was removed and the `Write Color Buffers`-only baseline restored. Do
not repeat strict rendering as this artifact's workaround; preserve rollback
`rpcs3-skyrim-strict-rendering-20261016-215935+0300`.
Reference photos under `screenshots/` show a high-contrast stippled mask
replacing shaded pixels across unrelated materials, not ordinary shadow
dithering. A title-only `MSAA: Disabled` trial kept its loading-model graphics
responsive but never entered gameplay: at 6:52 it was still loading with no
meaningful reads or new shader work. Stopping at 7:09 deadlocked RPCS3's RSX/SPU
join and opened its fatal reporter; only the remaining RPCS3/AppImage processes
were killed, ES-DE survived, and the baseline config was restored. Do not
repeat MSAA Disabled; preserve its log and rollback under
`rpcs3-skyrim-msaa-disabled-20261016-221104+0300`.
A title-only `Write Depth Buffer: true` trial then completed its interactive
loading screen but stayed black with music instead of entering gameplay. It
was still black at 5:35, with no game-data reads from 3:50 onward and no Vulkan
fault. Stopping again deadlocked RPCS3 and required killing only its exact core
process; ES-DE survived. The baseline config was restored and hash-verified.
Do not repeat Write Depth Buffer; preserve its log and rollback under
`rpcs3-skyrim-write-depth-20261016-222053+0300`.
A renderer-only OpenGL comparison used native `FD740 (freedreno)` OpenGL 4.6 on
Mesa 26.2.2 and reached gameplay at approximately the normal cache-warmed time.
The owner confirmed the shaded-region grey mask was clearly gone, isolating it
to the Vulkan/Turnip path. OpenGL exposed KDE's bottom panel and desktop;
clicking the panel only moved focus to another program, and switching back
showed Skyrim still rendering normally. RPCS3 exited cleanly at 5:22. Its
missing `GL_ARB_bindless_texture` produced 56 compile and 169 link
failures before RPCS3's async-recompiler fallback. OpenGL remains active only for
Skyrim. A KWin fullscreen helper was rejected after an 8:27 loading stall. The
replacement uses Qt/XCB with RPCS3's own `--fullscreen` flag only for Skyrim;
other RPCS3 games remain on Wayland. XCB gives proper fullscreen presentation.
Its first run reused the 212-file OpenGL pipeline cache and stalled too, proving
that the helper and its 853x406 initial geometry were not unique causes. Clearing
only that pipeline cache allowed gameplay, but default `Async Recompiler with
Shader Interpreter` later segfaulted worker `RSX.W2` at 4:17 after rebuilding
212 files. The active title config now adds `Shader Mode: Async Recompiler
(multi-threaded)`, avoiding the unsupported bindless interpreter path. On
2026-10-16 the owner played through the full intro and dragon sequence into the
second load; the run produced zero bindless failures, RSX segfaults, or freeze
markers, generated 502 pipelines, and exited cleanly back to ES-DE. Heavy action
still caused first-run stutter and one brief visual artifact but was playable.
Preserve `rpcs3-skyrim-opengl-async-success-20261016-235003+0300` as the known-good
config/log/cache snapshot. A warm-cache confirmation on 2026-10-17 reused all
502 files, loaded and played smoothly, expanded the cache to 621 pipelines, and
again exited cleanly to ES-DE with zero bindless failures, RSX segfaults, or
freeze markers. The owner still saw expected short-lived missing-shader/fallback
output while new scenes compiled and subtle white speckles in dark areas. Their
cause is not established; they are much less visible than the former Vulkan
mask. Earlier MSAA Disabled and Write Depth Buffer trials caused loading and
shutdown regressions under Vulkan; they have not been tested with the current
OpenGL/non-interpreter baseline and therefore are not globally ruled out.
Preserve the warm result under
`rpcs3-skyrim-opengl-warm-success-20261017-001558+0300`; this is the current
stable Skyrim baseline.
Dark Souls II BLUS41045 was prepared on 2026-10-17 as the next PS3 comparison.
Its 7,860,977,664-byte USA image is stored canonically at
`D:\ROMS\ps3\Dark Souls II (USA) (En,Fr,Es).iso` and on Armada at
`~/ROMs/ps3/Dark Souls II.iso`; both match SHA-256
`7ea686b11b6ad5c6440871dc4e67e3fe36b12d428498412f78e5c36e9d39f737`.
The transfer to Armada used only the USB-NCM endpoint. ES-DE lists it in Action,
Action RPG, Adventure, and RPG with public artwork. RPCS3's live database marks
BLUS41045 Playable and lists cumulative update 1.10, but the first comparison is
deliberately the disc version without that update. Its isolated
`config_BLUS41045.yml` starts with OpenGL and `Async Recompiler
(multi-threaded)` and intentionally omits Skyrim-specific `Write Color Buffers`.
The foreground launcher selects XCB for this OpenGL title. Launch, compilation,
graphics, audio, controls, performance, saves, and exit were not yet verified at
integration time. The first disc-version boot then completed its PPU build at
6:25 and initialized video, RSX, the draw-command thread, and initial SPU blocks
at 6:59. It remained completely black and silent through 11:58 with no physical
reads or meaningful log progress during the final five minutes. RSX, main PPU,
and one SPU thread continued consuming CPU in a repeatable tight-wait pattern.
RPCS3 ignored TERM and required killing only its exact core PID; ES-DE survived
and resumed. An unchanged warm-cache retry skipped the long PPU build, installed
about 2.0 GB of game data, showed graphics, accepted the owner's offline-mode
selection, played the intro, and briefly reached controllable gameplay with
audio. The transition was heavily loading and stuttering. At emulator time 7:29
the picture and controls froze after RPCS3 logged a fatal SPU `Unknown STOP
code: 0x0`. There was no kernel OOM, GPU hang, device loss, or segfault report.
The outer process again ignored TERM and required killing only its exact core;
ES-DE remained alive. Disc 1.00 is therefore bootable but not stable. Preserve
the caches and current OpenGL/async config; cumulative update 1.10 is the next
controlled experiment. Performance, normal saves/loads, and clean exit remain
unverified. Preserve the warm-run evidence under
`rpcs3-darksouls2-warm-crash-20261017-011100+0300`; see
`rpcs3-darksouls2-first-boot-2026-10-17.md`.
The integration backup is
`esde-rpcs3-darksouls2-20261017-003725+0300`; the collection backup is
`esde-collections-20261017-003726+0300`.
Sony's cumulative 1.10 update was then downloaded directly on Armada. Its
1,485,944,944-byte PKG data region matched the manifest SHA-1
`1444f1c8916fa507fe5dded5b23da2ad4b854e1f`; RPCS3's native installer reported
success and precompiled 248 PPU modules. Installed PARAM.SFO values independently
confirm BLUS41045 / 01.10 / category GD. The OpenGL/async title config was
unchanged, and the installer exited normally with ES-DE still active. Preserve
the pre-update rollback under
`rpcs3-darksouls2-pre-update-20261017-012518+0300` and install evidence under
`rpcs3-darksouls2-update-1.10-20261017-013633+0300`. The 1.4 GB PKG is retained
temporarily in `~/Downloads/rpcs3-updates/`. To roll back while RPCS3 is closed,
move only `dev_hdd0/game/BLUS41045` out of the active tree; do not remove
`BLUS41045_INSTALL` or the `NPUB31358-GAME_000` save. The first 1.10 launch
selected the installed update, skipped the long PPU build, showed a pictured
loading background and the normal loading screen, initialized video/audio, and
continued compiling SPU and OpenGL programs. At emulator time 3:10 it reproduced
the fatal SPU `Unknown STOP code: 0x0` with op `0x120000`; the process stayed
alive but nearly idle and retained the frozen window. There was about 4.3 GiB
memory available and no kernel OOM, GPU hang, device loss, or segfault. TERM was
ignored, killing only the exact core restored ES-DE, and the evidence is under
`rpcs3-darksouls2-1.10-fatal-20261017-014211+0300`. Update 1.10 is not a fix;
preserve it, the config, and caches until the next experiment or explicit
rollback.
The owner does not classify any current PS3 trial as playable on Armada. Partial
boot, rendering, input, or brief gameplay results are experimental progress and
must not be promoted to a playable designation without the owner's later
approval.
Before moving to an Android emulator, the next PS3 compatibility path is to test
one of RPCS3's own Linux ARM64 showcase games. The official 2024 Pi 5 showcase
contains God of War HD/Collection, Catherine, Naruto: Ultimate Ninja Storm,
OutRun Online Arcade, Hatsune Miku: Project DIVA F, and Drakengard 3; all were
still `Playable` in RPCS3's live platform-neutral database on 2026-10-16. This
is boot/gameplay evidence on Linux ARM64, not a Pocket 6 guarantee. Catherine is
the preferred next confidence trial if the owner has a lawful dump. See
`rpcs3-linux-arm64-compatibility-screen-2026-10-16.md`.
The owner resumed PS3 comparison testing on 2026-10-17 with Dark Souls II; its
inbox source remains intact after the two verified library copies were made.
Official Vita3K AArch64 v0.2.1 build 4187 is installed user-scoped with Sony
3.74 main/pre-install firmware and the separate font package. A vitaSnake
homebrew test reached Running with Vulkan on `Turnip Adreno (TM) 740` and one
`Xbox Series X Controller`. Use the Qt frontend forced to XCB through
`~/retroid-pocket-tools/launch-vita3k-game.sh`; the SDL frontend either crashes
on missing Wayland surface support or stalls under forced X11. A KDE desktop
shortcut is installed. The owner verified that the vitaSnake menu/game graphics,
controls, and audio work on the Pocket 6. A Select+Start clean-exit guard is
staged. Its first test reached Vita3K's desktop-only, default-No confirmation;
the disposable session required a forced stop. The prompt setting was backed up
and disabled so the guard can make a normal one-step close request. The revised
helper cleanly stopped the emulator while preserving ES-DE; one owner-observed
round trip remains. The working build remains pinned and startup update prompts
are disabled after a backed-up configuration change.
Do not integrate Vita into ES-DE yet. See
`vita3k-armada-trial-2026-10-16.md`.
The physical face-button layout is X top, B bottom, Y left, and A right.
RetroArch player 1 uses analogue-to-D-pad mode 1 so both the left stick and
D-pad provide directional input. A 2026-10-26 direct-view touch prototype
suppressed all normal frontend input and raised SIGBUS while being stopped, so
it was rolled back. Do not redeploy that prototype. Its replacement leaves
ES-DE's existing InputManager path intact. The owner verified its initial
completed-gesture implementation, including a one-item swipe, center-cover tap,
and clean game launch/return, on 2026-10-27. The active successor provides
direct manipulation in both the collection home carousel and a collection
gamelist: after a small horizontal direction lock, the visible carousel follows
the finger continuously and selection changes as item centers are crossed.
Release adds a short velocity-based continuation and snaps to an item, with
total travel capped at eight items; pausing before release suppresses stale
momentum. A short tap that starts and ends on the center collection or cover
selects it. Keyboard or meaningful controller input cancels an active drag
before normal dispatch, and ordinary controller/keyboard input otherwise
remains on InputManager. Menus and upper game media are not touch targets.
The owner verified home-carousel touch operation. Enabling ES-DE's
built-in `InputSwapButtons` setting made all physical controls unresponsive in
the owner's first test, so it was immediately restored to `false` and ES-DE was
restarted without changing the working touch build. Do not enable that setting
again as the RP6 A/B fix; use the narrower per-controller map below.
A complete per-controller mapping is now deployed at
`~/ES-DE/settings/es_input.xml` for virtual-controller GUID
`0300f5a35e040000120b000001000000`. It retains every ES-DE default mapping and
exchanges only A/B button IDs; X/Y, navigation, shoulders, sticks, and triggers
are unchanged. `InputSwapButtons` remains false. The tracked source is
`scripts/armada/es-de-rp6-input.xml`, SHA-256
`fc95d460a459824d91ce501062765309c86aca47d5720831bf11f18d0752d792`.
ES-DE started with the custom map; the owner verified touch navigation and the
intended physical A-confirm/B-cancel mapping on 2026-10-27.
A deliberate `systemctl --user stop`
during validation reproduced the generated autostart service's existing
five-second TERM timeout and systemd SIGABRT fallback at 00:55; the frontend
then restarted and remained active. Do not classify those two forced-stop
coredumps as a spontaneous touch crash.

On 2026-10-15 the owner verified and activated the custom
`~/Applications/ES-DE-collections-only.AppImage`. Its opt-in
`CollectionOnlySystemView` mode shows only custom franchise and genre
collections; platform systems remain loaded internally. The active 22
collections are GTA Games, Zelda, Gargoyles Quest, Action, Action RPG,
Adventure, RPG, Tactical RPG, Strategy, Shooter, Shoot 'em Up, Platformer,
Beat 'em Up, Fighting, Racing, Sports, Pinball, Puzzle, Rhythm, Simulation,
Party & Casual, and Settings. Preserve the official
`~/Applications/ES-DE.AppImage` as rollback and use
`scripts/armada/activate-esde-collections-only.sh` for backed-up launcher
switches. On 2026-10-25 the rule-based collection classifier was retired in the
repository. Collection membership is now an explicit local draft in
`scripts/armada/esde-collections.json`, using opaque hashes rather than private
filenames. The Library Inspector's Manage collections view creates, renames,
reorders, and deletes collections and changes individual memberships locally.
Its separate Publish to Armada action verifies the device, refuses while ES-DE
is running, backs up settings/collections, applies the complete draft, validates
it, and refreshes the snapshot. Ordinary Refresh from device remains read-only.
`configure-esde-collections.py` is now a manifest validator/apply/rollback
helper and contains no title or genre rules. This workflow change has not yet
published collection changes to Armada.
The prior 220-game generated baseline had 453 overlapping game memberships;
counts in the game-collection order above were
6/5/3/77/41/55/68/3/9/32/16/66/7/2/12/6/8/24/3/6/4.
On 2026-10-17 a separate Settings collection was added with one payload-free
Screen Mirroring utility, making the frontend totals 221 logical entries and
454 memberships while leaving the 220 games/453 game memberships unchanged.
GNOME Network Displays 0.99.0 is installed as a user Flatpak and is verified
with the owner's older Samsung Miracast TV for both picture and TV audio. The
working ES-DE entry must remain a background toggle: `toggle-miracast.sh`
starts collectible `rp6-miracast.service`, the manager routes audio after the
Miracast sink appears, and a short-lived KWin helper raises ES-DE. Selecting the
entry again stops casting and restores the speaker. The rejected foreground
version left ES-DE on its black launch surface and a touch could raise that
surface over both displays; do not restore it. Manage or roll back with
`configure-esde-miracast.py` while ES-DE is closed. Preserve the known-good
snapshot `esde-miracast-apply-20261017-180603+0300`.
On 2026-10-25 a second payload-free Settings utility, Bluetooth Headphones, was
installed. Live inspection proved that the paired JLab headset stayed connected
in A2DP while ES-DE and RetroArch followed the still-configured speaker default;
setting the Bluetooth sink as the global default and moving both streams fixed
audio immediately. `toggle-bluetooth-headphones.sh` now starts collectible
`rp6-bluetooth-headphones.service`, which connects the privately configured
paired device, forces A2DP, makes it the PipeWire default, moves current streams,
and retries after temporary loss. Selecting it again restores the prior output
and disconnects cleanly. It yields to Miracast, and route changes are refused
while screen mirroring is active. The device address exists only in mode-0600
device-local configuration; never add it to tracked files. Manage or roll back
with `configure-esde-bluetooth.py` while ES-DE is closed. Preserve
`esde-bluetooth-apply-20261025-221405+0200`. A current read-only collection pass
reported Settings 2 and 223 logical entries/456 memberships, but also exposed
one pre-existing Platformer difference; do not conflate or silently rewrite
that unrelated collection as part of Bluetooth maintenance.
Custom collections use favorites-first ordering with alphabetical order inside
the favorite and non-favorite groups; X toggles the favorite state and the list
reorders accordingly. Preserve `esde-collections-20261015-160554+0300` as the
pre-change rollback.
The first anonymous English metadata/artwork scrape completed on 2026-10-15:
ES-DE reported 198 successful and 10 skipped entries out of 208 processed.
A targeted clean-name retry resolved seven. Dustline is the owner's GBA racing
homebrew and is in Racing with local-project metadata/art. Its standalone Engine
Lab development ROM is also visible in Racing with a local-project screenshot
and remains excluded from multi-scraping. SNES Prince of Persia has manually
verified metadata/media. A later targeted no-metadata pass for the expanded
library succeeded for 29 of 34 entries. The only skipped logical games, Cave
Story and OpenTyrian PSP homebrew, now use concise manual metadata and artwork
extracted from their own EBOOT.PBP files. Before Dark Souls II was added, the
active Armada ROM tree had 452 files / 61,861,884,551 bytes and passed full
relative-path, size, and SHA-256 verification with no extras or temporary
fragments. Dark Souls II subsequently added one hash-verified
7,860,977,664-byte image; the rest of the tree was not rehash-audited during
that operation. The pre-addition 203 ROM launch entries all had descriptions
and genres, 194 had ratings, and ES-DE had 842 media files totaling 350,610,509
bytes. The alternate CIMA dump and standalone Legacy of
Goku II remain excluded in favor of the selected USA CIMA dump and combined
Legacy of Goku I & II cartridge. Raw DOS Tyrian and Windows Cave Story payloads
remain excluded because the curated library uses their PSP packages.

The active custom build applies `es-de-3.5-grid-paging.patch`,
`es-de-3.5-grid-row-navigation.patch`,
`es-de-3.5-carousel-five-jump.patch`, `es-de-3.5-global-search.patch`, and
`es-de-3.5-global-search-menu-scale-fix.patch`, plus
`es-de-3.5-smart-collections.patch` and
`es-de-3.5-collection-order.patch`, and
`es-de-3.5-marquee-title-fallback.patch` and
`es-de-3.5-gamelist-touch.patch`; its SHA-256 is
`c96bdfe1fce351afd0ee331d4e592f1cced5586ef90dfa5f9ff08b1c5c145d9e`.
The new binary admits ES-DE's built-in Favorites and Last played systems in
collection-only mode, caps Last played at 20, and presents those two automatic
systems before the exact custom order stored by the Collection Manager.
The selected `rp6-visual-grid-es-de` theme now uses the `rp6Stage` variant for
the game browser while leaving the existing collection home carousel unchanged
for a later separate pass. The home view retains its polished black/gold
background and the gold Favorites and Last played icons. Inside a collection,
the new layout has a matte-black wall, a glossy floor, a large framed live
screenshot/miximage, a subtle flipped screenshot reflection, and seven raised
covers with ES-DE's native live reflections. Side covers are progressively
smaller and quieter. The selected center cover gets an aspect-ratio-preserving,
bottom-anchored gold silhouette instead of a fixed rectangle, so short and
square box art remains attached without stretching. A center-only floor mask
reduces the selected reflection without weakening the side reflections. The
earlier `rp6Grid` variant remains selectable as a fallback.
The game-view help strip and custom paging hint are hidden. The screenshot,
floor, carousel, and reflection baseline are shifted down by eight percent of
the display, placing the covers on a `0.90` floor anchor. Scraped marquee/title
art is centered at the top and may overlap the screenshot frame; the old corner
title is removed and there is no generated text-title fallback.
D-pad/left analogue Left/Right moves one game; Up/Down and L1/R1 move five.
`QuickSystemSelect` is disabled so it does not consume L1/R1; use B to return to
the collections. Preserve the backups
`esde-grid-row-nav-20261015-033502+0300` and
`esde-rp6-grid-20261015-033504+0300` for the prior grid, and
`esde-carousel-steam-silent-20261015-224819+0300` plus
`esde-rp6-grid-20261015-224959+0300` for the immediately preceding build and
theme. The first stage install is backed up as
`esde-rp6-grid-20261026-175516+0200`. Startup and theme parsing are clean with no
theme errors or warnings. The aspect-ratio-aware rim and center-reflection
correction is backed up as `esde-rp6-grid-20261026-181315+0200` and also loaded
cleanly. A subsequent `-0.073` carousel offset aligns the selected cover and
its native reflection with the rim's `0.82` floor anchor; preserve the
pre-change backup `esde-rp6-grid-20261026-181642+0200`. Owner visual/navigation
verification of the adjusted stage remains pending.
The adaptive gold cover silhouette is currently hidden for a clean comparison;
its theme element remains available. Preserve the pre-disable rollback
`esde-rp6-grid-20261026-181801+0200`.
The pre-title-fallback AppImage is preserved under
`esde-marquee-title-fallback-20261026-182927+0200`, and the theme immediately
before the help/title/downshift pass is under
`esde-rp6-grid-20261026-182938+0200`. The rebuilt frontend and revised theme
started and loaded cleanly on 2026-10-26; owner visual confirmation remains
pending.
The first title pass accidentally declared `gameNameFallback` as a scrolling
container, bypassing the frontend's ordinary-text visibility hook. Making it a
plain component exposed a second mismatch: collection entries could display
source-game marquee art while still reporting no marquee to the conditional
hook, leaving titles such as `Alundra [PSX]` underneath. The active theme
therefore removes `gameNameFallback` entirely and uses only marquee art. Its
maximum is `0.768 0.252`, 20 percent below the preceding oversized pass.
Preserve `esde-rp6-grid-20261026-183318+0200` before the first correction and
`esde-rp6-grid-20261026-183629+0200` before the marquee-only correction.

The custom build also provides transient global title search on R3; L3 retains
random selection. Matching is case-, punctuation-, and accent-insensitive and
requires every query token in any order. It filters every custom collection,
hides empty categories after returning to the carousel, and preserves an empty
current category rather than jumping elsewhere. A query with no matches shows
a dedicated zero-results view where R3 changes or clears the search. The query
is not persisted across ES-DE restarts. Automated keyboard-input tests covered
a Zelda match, clearing the query, and opening/closing the Start and Select
menus afterward with no font-size warnings; the owner then verified R3 search
and normal menu sizing. The first search build constructed overlay text before display
initialization and froze all menu fonts at ES-DE's three-pixel minimum. The
follow-up patch creates those components during preload instead. Preserve
`esde-global-search-20261015-165609+0300` as the pre-search-build rollback.

KDE remains the default Armada session, and a user-scoped autostart link now
can open the selected `armada-es-de.desktop` launcher after login. Exiting
ES-DE reveals the desktop rather than ending or replacing the session. Manage
this with `scripts/armada/es-de-desktop-autostart.sh`. The first reboot test on
2026-10-15 reached the custom collection-only launcher, but no local controls
or shutdown menu responded. Armada's unsaved controller preference had
defaulted to `deck-uhid`, which exposed no SDL/evdev gamepad, and ES-DE logged
only a keyboard. A graceful remote reboot recovered KDE, and autostart was
disabled over SSH. Although KWin logged repeated DRM atomic-commit warnings,
the same warnings recurred during a later owner-observed responsive session, so
they were not the apparent cause. In a controlled nonpersistent test, Armada's
supported `xbox-series` target restored virtual `js1`; the owner verified ES-DE
navigation and A/B plus RetroArch launch, controls, Select+X menu, Select+Start
exit, and return to ES-DE. Armada's system-wide controller tool required an
interactive administrator password, so `/etc/armada/controller.conf` remains
absent. Instead, the owner approved a user-scoped preflight at
`~/retroid-pocket-tools/es-de-desktop-autostart-launch.sh`. The managed KDE
autostart entry runs it to select `xbox-series`, wait for `js1`, and launch the
AppImage chosen by `armada-es-de.desktop`; failure leaves KDE available. A
2026-10-15 reboot confirmed the wrapper, virtual controller, and ES-DE's fresh
controller detection; the owner then verified that the rebooted launcher was
fully responsive.
The previous helper and legacy autostart link are backed up under
`controller-autostart-20261015-041827`. Use
`scripts/armada/es-de-desktop-autostart.sh disable` for rollback.

On 2026-10-15 all 12 locally installed Steam games with Steam-generated desktop
shortcuts were imported without copying game payloads or exposing a Steam tile.
`scripts/armada/import-steam-esde.py` manages the launcher copies, English
metadata, covers, screenshots, status checks, and rollback; Steam remains
responsible for authentication, installation, updates, compatibility layers,
and cloud saves. The owner verified that the Bastion pilot launches, although a
cold start showed Steam after about 40 seconds and the game after another one
to two minutes. Support runtimes, Proton/FEX, redistributables, account data,
and the uninstalled cloud library were excluded. Preserve
`esde-steam-import-20261015-221749+0300` and
`esde-collections-20261015-221758+0300` as the completed import rollbacks.
The original KDE autostart preflight started `/usr/bin/steam -silent`
asynchronously before ES-DE. On 2026-10-16 the owner found Steam's full library
window resident behind the frontend. The idle client used about 420 MiB RSS and
nine web helpers used about 1.06 GiB RSS; a clean shutdown reduced system used
memory from 3.6 to 2.7 GiB. The prewarm was removed. Steam now starts silently
only when a Steam title is selected. If the foreground guard started the client,
it requests a normal Steam shutdown after that game exits; an already-running
user-started Steam session is left alone. Preserve the prior preflight/wrapper
under `steam-on-demand-20261016-225455+0300`.
The owner previously verified that a game exits directly back to ES-DE and that
only an acceptable download popup appeared during launch. That responsiveness
exposed a race: stock ES-DE marks Steam
launches `%RUNINBACKGROUND%`, so another game could be selected while the first
was still preparing. The active custom `steam` system now calls
`~/retroid-pocket-tools/launch-steam-game.sh` in the foreground. It takes an
exclusive launch lock and follows Steam's `gameprocess_log.txt` until the app is
removed from Steam's running list; ES-DE therefore remains in launch state until
the game exits. Manage the reversible system override with
`configure-esde-steam-launch-guard.py`; preserve
`esde-steam-launch-guard-20261015-230606+0300` and the pre-stop gamelists under
`pre-steam-launch-guard-20261015-230518+0300`. Wall World 2 confirmed the
foreground guard tracks the sole Steam app through exit, but also exposed that
KDE's panel becomes visible when a game retains windowed mode over ES-DE's black
launch surface. The wrapper now temporarily loads
`force-steam-game-fullscreen.js`. The first version failed to recognize the
Proton window and left the suspended ES-DE surface above it, producing a black
screen. The corrected rule matches only `steam_app_*`, removes its decoration,
sizes it to the output, keeps it above the panel, and explicitly activates it.
Live inspection confirmed the game window was active, borderless, and marked
above; owner visual verification and a fresh launch remain pending. Preserve
`esde-steam-fullscreen-20261015-231505+0300`.
During the pilot, the GBA gamelist was found at zero bytes; no other gamelist
was affected. It was preserved under `gba-gamelist-zero-20261015-221300+0300`
and restored from the latest verified 15:24 metadata backup before collections
were written. Back up all gamelists before future managed stops.

Epic and GOG remain deferred. Reuse Heroic's `heroic://launch` shortcuts, keep
Heroic responsible for provider state, and test one installed game per provider
for controller input, exit, focus restoration, and return to ES-DE before bulk
import. Do not inspect secrets or the uninstalled cloud library, and do not
expose storefront source-platform tiles.

Treat every item above as user-reported context until it is independently
observed. Record installed versions and device-specific details only after a
fresh inspection.

The local library inspector now has a cached Library sync view comparing
canonical `D:\ROMS` with Armada by platform, size, and SHA-256. "Missing from
canonical" means Armada-only; canonical-only content is "Not deployed." An
independent 2026-10-17 Fedora 44/AArch64 baseline found 207 exact matches, no
canonical-only games, two Armada-only PS3 games, and no same-path differences.
Later that day, an owner-approved cable-only reconciliation copied only
`Terraria.iso` and `Skyrim.iso` from Armada into `D:\ROMS\ps3`, verified both
against their cached Armada SHA-256 identities, and left the deployed copies
untouched. The follow-up comparison found 209 exact matches and zero entries in
all three discrepancy categories.
The scan fixed the logical-ROM classifier so `.bin` exclusion applies only to
PSX track files and no longer hides the canonical Mega Drive `.bin` title.
Mutation controls are off by default and require `-EnableLibraryChanges`.
Automatic deploy, inbox download, and verified Armada removal are allowlisted
only for GB, GBC, GBA, NES, SNES, Mega Drive, and N64. PSX, PSP, PS2, and PS3
always require a manual coding-agent workflow. Downloads stage under ignored
`ROMs\_inbox\from-armada`; they never enter `D:\ROMS` automatically. Removal
requires an exact canonical recovery match, explicit confirmation, and ES-DE
closed. The operations do not rewrite ES-DE metadata or collections.

## Agent operating rules

1. Identify the currently booted OS before running OS-specific commands.
2. Prefer read-only inspection. Explain risk and obtain explicit approval
   before flashing, repartitioning, rooting, unlocking, formatting, replacing
   boot components, or changing Android/Armada system files.
3. Back up the affected configuration and document a rollback before a risky
   or difficult-to-reverse change.
4. Never expose or commit passwords, SSH private keys, account tokens, Wi-Fi
   credentials, ROMs, BIOS files, save data, or personally identifying logs.
5. Do not inventory game or ROM filenames unless the task requires it.
6. Do not assume Armada's documented default credentials are still valid. Use
   key-based SSH where possible and keep connection details in local-only
   configuration rather than tracked files.
7. Do not run broad network scans. Prefer USB ADB, a saved SSH host, the
   device's displayed IP address, or a narrowly scoped local check.
8. Distinguish observations from assumptions. Timestamp observations likely to
   become stale and include the OS/build from which they were collected.
9. Keep `readme.txt` useful to a human owner. Keep technical topology,
   dependencies, constraints, and source links in `architecture.md`.
10. Preserve Android user data and the Armada SD card unless the owner
    explicitly requests otherwise.
11. A question that requires the owner's answer must end the current turn and
    return control to the owner. Never ask such a question and then keep
    waiting, monitoring, or operating tools in the same turn; the interface
    does not allow the owner to answer until the turn has ended.
12. Treat `D:\ROMS` as the canonical collection and each Retroid OS as a
    deployment target. Removing a title from Android or Armada is not a library
    deletion. When processing `ROMs\_inbox`, verify the item, place the accepted
    canonical copy in the matching platform folder under `D:\ROMS`, and handle
    device deployment as a separate decision. Never commit either inbox or
    library payloads.
12. During an owner-requested live monitoring turn, check
    `monitor-feedback.md` after every monitoring sample, normally every 30 to
    60 seconds. Treat newly saved text under `Current message` as owner feedback
    for the active task. Do not edit or clear the mailbox while monitoring,
    because the owner may be writing at the same time.
13. This workspace is operated through the Msty Studio frontend, not the Codex
    frontend. Use the configured Playwright MCP for browser interaction and
    browser-based visual verification. Do not improvise alternate browser
    automation through Computer Use, command-line headless browsers, or direct
    debugging protocols. If Playwright MCP is unavailable, report that blocker
    and obtain the owner's direction before using a fallback.

## Suggested inspection sequence

### Android boot

Use ADB when USB debugging has been authorized:

```text
adb devices -l
adb shell getprop ro.product.model
adb shell getprop ro.build.fingerprint
adb shell getprop ro.build.version.release
adb shell getprop ro.build.version.security_patch
adb shell getprop ro.boot.slot_suffix
adb shell df -h
```

Avoid `adb root`, remounting, package removal, settings writes, and recursive
storage listings during routine inspection.

### Armada boot

Prefer Armada Tools/Armada Control for supported maintenance. If SSH has been
enabled, first collect only basic facts such as `hostnamectl`, `/etc/os-release`,
`uname -a`, `lsblk`, `df -h`, and relevant service status. Do not expose Steam,
Epic, or GOG account material in command output.

The verified management routes are key-based Wi-Fi SSH and the optional
runtime USB NCM link to user `armada`; keep current addresses and the private
key outside this repository. Armada does not expose Android-style MTP or ADB.
For a direct cable connection, use `scripts/armada/rp6-usb-transfer.sh`; its
fixed Armada endpoint is `169.254.77.1`, it is nonpersistent, and it was
verified with wired SSH/SCP. The installed OS is an Armada beta bootc
deployment on Fedora 44. Its root is immutable, so prefer documented `/etc`
overrides, home-directory configuration, containers, or Armada's own controls
over altering `/usr`.

`armada-session-default.service` originally reset SDDM to Steam Gaming Mode at
boot. The approved reversible drop-in now changes it to `default-desktop`.
Preserve that override unless the owner asks to return to gaming-first, and
verify it across reboot and OS update.

Do not record from the microphone merely to test it. First establish the
correct Pocket 6 DMIC/ADC mixer route, prepare a rollback, and obtain the
owner's explicit approval for a short capture test.

## Documentation practice

- Add stable architecture knowledge and upstream references to
  `architecture.md`.
- Add owner-facing procedures and recovery notes to `readme.txt`.
- For experiments, record date, booted OS, goal, exact change, result, and
  rollback. Create a dedicated notes file when the entry would clutter the
  overview documents.
- Revalidate upstream status before relying on an issue or pull request.
