# Retroid emulator update, December 21, 2026

Armada 20261109.dfed5d6, Linux 7.2.6 AArch64, 4096-byte pages.
The update used USB NCM. ES-DE was closed before and after the operation.
The RetroArch application remains at 1.22.2. The OS, frontend, controller
profiles, other emulators and game library were left alone.

## Installed files

The [ARMSX2 Linux ARM64 AppImage](https://github.com/ARMSX2/ARMSX2/releases/tag/3.0.4)
replaced 2.9 at `~/Applications/ARMSX2.AppImage`. Its published SHA-256
matched the staged and installed files. The existing ES-DE wrapper uses
`-batch -fullscreen`. Both arguments are supported. A cloned profile passed
`-testconfig`, which migrated thread settings there. The live profile is
untouched and may migrate on its first normal start.

The eight [Libretro Linux AArch64 builds](https://buildbot.libretro.com/nightly/linux/aarch64/latest/)
are dated December 20. Each archive contained one matching AArch64 ELF
library verified against the buildbot index CRC. The PC calculated SHA-256
for each binary and the handheld verified staged and installed copies.
The local trial installers record the digests. The buildbot latest URLs
move, so use the private PC snapshot to reproduce this exact set.

| Core | Reported by the installed library |
|---|---|
| Gambatte | v0.5.0-netlink c0d68b5 |
| Genesis Plus GX | v1.7.4 51348f6 |
| Beetle PSX | 0.9.44.1 0e58788 |
| Mesen | 0.9.9 |
| mGBA | 0.11-199-0756cfb |
| ParaLLEl N64 | 1.0 df52ac4 |
| PPSSPP | v2.0.1-97-g3a2a3fb |
| Snes9x | 1.63 af870e0 |

Updated [PPSSPP support files](https://buildbot.libretro.com/assets/system/PPSSPP.zip)
in `system/PPSSPP` while retaining the existing extra language file. The
Vulkan override and data ROM check still pass.

## Verification

Each staged core ran a local game in the installed Flatpak with a private
copy of the profile, network disabled and test audio muted. The final runs
initialized a Pulse audio driver, established video geometry and exited
normally. Most tests ran for 90 frames. PPSSPP rendered on Turnip at 640
frames. All eight installed libraries passed a separate API and symbol check.
Soulcalibur III reached its display mode selector under ARMSX2 with Vulkan
and SDL controller detection. The exact emulator window closed normally.
These checks do not establish gameplay performance, audible sound, physical
controls or compatibility with existing save states.

Beetle PSX logged eight invalid option lookups, including with a fresh
profile. The messages persist with a working picture. Harmful Park was
black through 2050 frames with the old boot setting. The previous core
displayed its loading screen at 900 frames. On the new core changing only
`beetle_psx_skip_bios` to `enabled` restored that screen at 900 frames and
Metal Slug X displayed its loading screen at 950 frames. The option is set
in `config/Beetle PSX/Beetle PSX.opt`. No external PS1 firmware was added.

## Recovery

Private device checkpoint `~/retroid-pocket-backups/emu-update-20261221`.
The original 910 files under `before/` match `before.sha256`. The Windows
copy in `backups/emu-update-20261221/before.tar` passed archive and individual
file verification. Its SHA-256 is
`9c05a210ce001e7d589536b3619e39b0fdd784136a5ce13d6b30c8bff138f145`.
The separate installed manifest covers 183 files. The other 732 originals
matched after installation. Keep these private archives out of version control.

Close the emulators, save current profiles separately, and verify
`before.sha256` from inside `before/`. The `exchange/` tree preserves
the four original targets at home-relative paths. For PS2 restore only
`Applications/ARMSX2.AppImage` and, if already migrated, compare the saved
`.config/ARMSX2/inis/PCSX2.ini` before restoring its thread settings. For
RetroArch restore the affected library in
`.var/app/org.libretro.RetroArch/config/retroarch/cores`. Pair a PPSSPP
rollback with the former `system/PPSSPP` folder, or a PS1 rollback with the
previous Skip BIOS value. Preserve later game saves, memory cards and states.
