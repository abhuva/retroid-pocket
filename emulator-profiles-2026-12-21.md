# Retroid emulator profiles, December 21, 2026

Armada 20261109.dfed5d6, Linux 7.2.6 AArch64, RetroArch 1.22.2, ES-DE
3.5.0 collections-only, ARMSX2 3.0.4. Deployed over USB NCM. N64 and
PS3 were excluded. ES-DE was closed before and after deployment.
This follows the [eight-core and ARMSX2 update](emulator-update-2026-12-21.md).
The active installation now has 11 RetroArch cores. No game images,
Windows library entries, controller shortcuts or ES-DE collections were
changed by this deployment.

## Everyday controls

Start games from their usual collections. Select+X opens the emulator
menu and Select+Start exits. Select alone in ES-DE still opens
Quick settings. On PS2, double tapping
the screen no longer requests a windowed display. This is the global
`[UI]` setting `DoubleClickTogglesFullscreen = false` in
`~/.config/ARMSX2/inis/PCSX2.ini`. The [touch setting and its rollback](scripts/armada/README.md#es-de-and-ps2-trial)
are independent of game resolution. Physical touch confirmation is pending.

## What launches

- PSP uses the existing Vulkan PPSSPP core at 1920x1088 with frameskip
  disabled. The reported frontend geometry is 1920x1080.
- PS1 uses Beetle PSX HW 0.9.44.1 0e58788 with a local Vulkan override,
  OpenBIOS and Skip BIOS. Core defaults are 4x, PGXP memory only and
  perspective correction. These apply to Breath of Fire III and IV,
  Final Fantasy IX, Final Fantasy Tactics and Harvest Moon Back to Nature.
  The other 25 collection entries have per-game native resolution options
  with PGXP off for 2D art. New games inherit the 4x defaults.
- NES uses Mesen2 2.0.0. ES-DE calls this command MesenCE. The custom
  systems file puts it and Beetle PSX HW first in copies of the ARM Linux
  NES and PSX command lists. The old cores are still installed.
- Super Castlevania IV, Chrono Trigger and Super Metroid have an
  `altemulator` of `bsnes` in the SNES gamelist. Keep
  `AlternativeEmulatorPerGame` enabled. bsnes 115 uses fast PPU,
  Mode 7 perspective correction and 4x Mode 7 scaling. Other games keep
  Snes9x, including the game with existing SRAM.
- ARMSX2 uses `upscale_multiplier = 2` under `[EmuCore/GS]` in four
  new files under `~/.config/ARMSX2/gamesettings`. Global 1x, Basic
  blending, SSX 3 and Champions Full blending, and double-click off remain.

| Game | Profile | Startup frames/s | Screen observed |
|---|---|---:|---|
| Katamari Damacy | SLUS-21008_FA7E3081.ini | 59.34 | Memory card prompt |
| Soulcalibur III | SCES-53312_3BA95B70.ini | 48.93 | Display mode selector |
| Okami | SLES-54439_891F223F.ini | 49.18 | Language selector |
| Dragon Ball Z Budokai Tenkaichi 4 | SLUS-21978_428113C2.ini | 59.30 | Intro |

These are emulator PerfLog averages over 16 to 22 seconds with copied
profiles and muted sound. PAL targets 50 and NTSC targets roughly 60.
They do not measure gameplay speed. The trial OSD confirmed scaled output.

## Rebuild and maintenance

The device uses `~/Applications/ES-DE-collections-only.AppImage` and
`~/.var/app/org.libretro.RetroArch/config/retroarch`. Keep the global
OpenGL driver and core-specific Vulkan overrides separate. The global
ARMSX2 multiplier remains 1. The two existing Full blending files are
`SLES-51697_2326C5C8.ini` for SSX 3 and `SLES-52325_75D86958.ini` for
Champions of Norrath. These files contain a different setting from the
four scale profiles.

1. Close ES-DE and the affected emulators. Back up the current profiles,
   cards and XML. The pinned RetroArch installer provisions binaries and
   defaults. It does not reproduce game-specific choices or copy saves.
   The buildbot latest URL changes. Use the verified private archives
   if the downloaded hashes no longer match.
2. Before rebuilding the frontend, preserve `~/ES-DE/custom_systems`.
   Older copies of `install-emulation-trial.sh` replace its XML files
   and the desktop launcher. The revised workspace copy keeps existing
   ES-DE mappings and the selected desktop launcher. On a fresh setup
   merge the PSX and NES commands with the corresponding Linux ARM lists.
   Check that the first commands use `mednafen_psx_hw_libretro.so` and
   `mesen2_libretro.so`. Keep the existing PS2 launcher and other systems.
3. Keep the 25 title-specific `.opt` files in `config/Beetle PSX HW`.
   Match filenames to the launch file stem, including any region suffix.
   Preserve the latest `saves/Beetle PSX HW` directory. The old software
   and HW directories have been independent since the initial copy.
4. Merge the SNES tags into the current `~/ES-DE/gamelists/snes/gamelist.xml`
   and preserve newer play history. Restore only missing ARMSX2 keys
   for the exact serial and CRC in the table. Check global double tap
   and both Full blending overrides after any rebuild.

## Validation

The three December 20 [Libretro ARM64 builds](https://buildbot.libretro.com/nightly/linux/aarch64/latest/)
passed archive, CRC, ELF, API, symbol and SHA-256 checks. The installer
pins their hashes. The original deployment tested its new configuration
section in a scratch profile. The later offline checks cover the full
RetroArch installer with simulated Flatpak and archive downloads.

Bounded launches used isolated profiles. Burnout Legends and Ghost of Sparta
rendered intros. Breath of Fire III reported Vulkan 4x and Harmful Park
loaded at both 4x and 1x. The installed HW core read a copied memory card
before writing and its final hash matched. All eleven card copies matched
the originals. Both NES games and the three selected SNES games displayed
startup graphics. Short samples during black transitions were repeated
through visible scenes. Specific Mode 7 effects, sustained gameplay,
physical controls, audible sound and in-game save/load remain untested.
The installed frontend parsed a copy of the deployed library with no warnings
or errors and exited cleanly. The startup tests launched emulators directly.

## CodeRabbit review and follow-up

The December 21 review covered the two deployment records, RetroArch and
ES-DE installers, and ARMSX2 configurator. Private backups, device logs,
game data and unrelated workspace changes were excluded.

- **Major**. An existing Beetle profile could retain the disabled Skip
  BIOS option after a core upgrade. With the built-in OpenBIOS this had
  stalled Harmful Park. The revised installer checks the software and HW
  profiles before making changes and stops with the file and key to
  review. The live device already had both settings enabled.
- **Confirmed during follow-up**. CodeRabbit asked whether creating per-core
  options could hide inherited values. [RetroArch 1.22.2 option selection](https://github.com/libretro/RetroArch/blob/v1.22.2/runloop.c#L1137-L1158)
  uses a global fallback when a per-core file is missing. The installer
  now preserves inherited settings and distinguishes software and HW keys.
- **Additional local finding**. A repeat frontend install could replace
  the custom XML and collections-only launcher. Existing ES-DE entries
  and mappings now survive a repeat install.

The [offline regression test](scripts/armada/test-emulator-profiles.sh)
uses the original 11 core archives and PPSSPP assets. Clean setup, repeat
installation, custom PSP resolution, native PS1 game options, a test save,
OpenBIOS rejection before Flatpak, default and custom global options,
global-only precedence and frontend preservation passed. The private
CodeRabbit result is `review-initial.jsonl` in the Windows checkpoint.
Post-fix verification used the offline test and Bash syntax checks.
No installer was rerun on the live device.
These changes affect the workspace scripts for future installations.

The public PR review also covered numeric global-option flags, relative
profile paths, game-specific PSP rollback and upgrade ordering. Follow-up
offline tests checked both `1` and `true`, rejection of ambiguous paths,
and Beetle defaults before downloads. A conflicting asset backup and a
simulated failure of the last PPSSPP core rename both left the previous
pair intact. A subsequent successful retry installed the intended pair.

## Recovery

Private checkpoint `~/retroid-pocket-backups/emu-enhance-20261221` and
Windows mirror `backups/emu-enhance-20261221`. Both archives passed SHA-256
and member verification. The 453 original files include saves, profiles
and ES-DE XML. Of these 450 stayed byte-identical. The 50-file deployed
overlay contains 47 additions and three replacements. Keep archives private.
The three changed files were `config/PPSSPP/PPSSPP.opt` in RetroArch,
`ES-DE/custom_systems/es_systems.xml` and `ES-DE/gamelists/snes/gamelist.xml`
under the home directory. The additions comprised three cores, four
core configuration files, 25 game options, 11 copied memory cards and
four PS2 profiles.

| Private Windows archive | SHA-256 |
|---|---|
| `before.tar` | `83edec90200ceec8d18915582f0dbc40ed1cbb97f15739887643b990789d1a6a` |
| `after.tar` | `615dd6ead5112cbdaef560134cb9b5cbb6ae634fd12288f95629ebfd817bea20` |

During the December 21 follow-up both Windows archives and all listed
members passed another checksum check. Read-only inspection on Armada
at 04:07 EET matched all 50 deployed files and 450 preserved originals.
The running RetroArch process had the Beetle PSX HW library loaded.
The read-only check left the game and ES-DE running.
These hashes describe that point in time. Later gameplay may change
cards, options and history legitimately.

Close ES-DE and the emulators and back up subsequent changes first. Verify
`before.sha256` inside `before/` and `installed.sha256` from the home
directory. Preserve newer metadata, saves and play history when merging.

1. For a demanding PSP title, save a game-specific 1440x816 override
   under Select+X, Core Options, Manage Core Options. For full rollback,
   restore 480x272 in `config/PPSSPP/PPSSPP.opt`. For each game with an
   override, set the same resolution in its game-specific options too.
   If the override only changed resolution, remove that override via
   Manage Core Options so the game inherits the core default.
2. To undo PS1 or NES selection, remove only its added system block in
   `~/ES-DE/custom_systems/es_systems.xml`. For PS1, reconcile newer
   `saves/Beetle PSX HW` cards with `saves/Beetle PSX` by title first.
   The former software cards are snapshots. Keep both sets.
3. Remove just the three bsnes tags to resume Snes9x and reconcile later
   in-game saves if needed. Keep both profiles and avoid cross-core states.
4. Move aside only the affected new PS2 profile to return to native scale.
   Preserve other keys if the profile has been edited since installation.

RetroArch paths are relative to
`~/.var/app/org.libretro.RetroArch/config/retroarch`. Retaining unused
cores is harmless. The private overlay is a deployment snapshot and should
never be copied wholesale over later progress.
