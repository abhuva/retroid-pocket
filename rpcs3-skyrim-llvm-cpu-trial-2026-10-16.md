# Skyrim RPCS3 LLVM CPU target trial — 2026-10-16

## Scope

- Booted OS observed before the trial: Armada / Fedora 44, kernel 7.2.3.
- Device: Retroid Pocket 6 (ARM64).
- Title: Skyrim BLUS30778 with the installed 1.09 update.
- Goal: test the aPS3e ARMv9 workaround against RPCS3's matching title-specific
  `Core.Use LLVM CPU` setting without changing Terraria or global RPCS3 state.
- Existing `Video.Write Color Buffers: true` remained enabled.

## Changes and rollback preparation

The original title configuration and the v1.09 `cortex-x3` executable cache
were preserved under:

```text
~/retroid-pocket-backups/rpcs3-skyrim-cortex-x1-20261016-174853+0300
```

Only Skyrim's v1.09 cache generation was moved for each fresh build. The older
v1.00 cache, installed 1.09 game update, disc image, controller profile,
Terraria configuration, and ES-DE metadata were not changed.

## cortex-x1 result

- RPCS3 accepted `Use LLVM CPU: cortex-x1` in the BLUS30778 title config.
- The fresh build completed 190 Skyrim PPU objects and 59,483 SPU blocks.
- After initialization, six emulation cores remained saturated.
- No new RSX work was submitted and meaningful I/O stopped.
- The state was unchanged through 11 minutes 17 seconds.
- RPCS3 ignored TERM and required KILL; ES-DE remained running.

## cortex-a55 result

- RPCS3 accepted `Use LLVM CPU: cortex-a55` in the same isolated title config.
- The fresh build completed 190 Skyrim PPU objects and 59,490 SPU blocks.
- It reproduced the same six-core saturation and no-RSX state.
- The state was unchanged through 11 minutes 31 seconds.
- RPCS3 again ignored TERM and required KILL; ES-DE remained running.

## Final state

The failed trial was rolled back completely:

- `config_BLUS30778.yml` again contains only `Video.Write Color Buffers: true`.
- The original 190-file v1.09 `cortex-x3` title cache is active again.
- The 97 shared X1 and 97 shared A55 compiler objects were removed from the
  active cache and preserved in the backup.
- Both trial title caches and compressed RPCS3 logs are retained in the backup.

The ARMv9 LLVM CPU-target workaround did not resolve Skyrim's Armada RPCS3
failure. Do not repeat X1 or A55 as a Pocket 6 fix unless upstream behavior
changes. Before considering another emulator, screen replacement test games
against RPCS3's official Linux ARM64 evidence. See
`rpcs3-linux-arm64-compatibility-screen-2026-10-16.md`.
