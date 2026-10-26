# RPCS3 Dark Souls II first boot — 2026-10-17

## Scope

- OS: Armada Fedora 44 on the Retroid Pocket 6.
- RPCS3: official ARM64 v0.0.43-20311-17543d27 portable AppImage.
- Game: Dark Souls II, BLUS41045, disc version 1.00.
- Image SHA-256: `7ea686b11b6ad5c6440871dc4e67e3fe36b12d428498412f78e5c36e9d39f737`.
- Title config: OpenGL and `Async Recompiler (multi-threaded)`; no `Write Color Buffers` override.
- Presentation: Qt/XCB with RPCS3's own fullscreen request.

The image reached Armada through USB NCM only. The cable was later disconnected
so the device could charge; the remainder of the read-only monitoring used the
saved Wi-Fi SSH route with the owner's approval. No game data was transferred
over Wi-Fi.

## Observed sequence

- ES-DE launched the foreground wrapper at 00:40:46 local device time.
- RPCS3 identified BLUS41045 and initialized Mesa 26.2.2 OpenGL 4.6 on
  `FD740 (freedreno)` at emulator time 0:04.
- Eight PPU LLVM workers built the new cortex-X3 cache at full CPU load. The
  last PPU module completed at 6:25.
- At 6:59 RPCS3 selected the video configuration, initialized RSX state and the
  draw-command thread, compiled initial SPU blocks, and read several bundled
  shader/font resources from the disc.
- The owner then saw a completely black screen with no audio. It remained that
  way through emulator time 11:58.

During the final five-minute observation window, RPCS3 performed no additional
physical reads (`read_bytes` remained 136,691,712). The log added only periodic
performance and syscall counters; it recorded no new shader, frame, audio,
storage, or fatal-error event. The repeatable thread pattern was approximately
27% RSX, 66% main PPU, and 98% for `SPU[0x2000100]`, with roughly 7.0 GB RAM in
use. This is a tight emulation wait, not unfinished PPU compilation.

RPCS3 ignored a normal TERM request for eight seconds. Only the exact
`AppRun.wrapped` core PID was then killed. Its AppImage wrapper and mount helper
exited automatically; ES-DE remained alive and returned to the frontend.

## Result and next step

The first disc-version boot is classified as a post-initialization black-screen
stall. It does not identify OpenGL, XCB, or the unpatched disc as the cause.
Preserve the generated PPU/SPU cache. The clean next experiment is one unchanged
warm-cache retry; install cumulative update 1.10 only if that retry reproduces
the stall.

The complete run log and title config are preserved on Armada under:

```text
~/retroid-pocket-backups/rpcs3-darksouls2-first-boot-20261017-005617+0300
```

## Unchanged warm-cache retry

The unchanged retry started at approximately 01:00 local device time. It
skipped the long PPU build, installed about 2.0 GB of game data under
`dev_hdd0/game/BLUS41045_INSTALL`, and created a 14 MB initial save directory
named `NPUB31358-GAME_000`. The owner saw the first rendered graphics, selected
offline mode, watched the intro, and briefly reached controllable gameplay.
Audio, rendering, and camera input therefore work on this configuration, though
the transition into gameplay was heavily loading and stuttering.

At emulator time 7:29 the picture and controls froze. RPCS3 logged this fatal
SPU event:

```text
SIG: Thread terminated due to fatal error: Unknown STOP code: 0x0
```

The outer RPCS3 process remained alive and retained the frozen fullscreen
window. There was no kernel OOM, GPU hang, device-loss, or segfault report;
system memory still showed about 3.8 GiB available. RPCS3 again ignored TERM,
so only its exact core PID was killed. The AppImage wrapper closed and ES-DE
remained alive.

This materially improves the result from black screen to brief gameplay, but
disc version 1.00 is not stable on this Pocket 6 configuration. Performance,
normal saving/loading, and clean exit remain unverified. The next controlled
experiment is the official cumulative 1.10 update without changing the current
OpenGL/async title settings or clearing the caches.

The warm-run log, title config, and live process/memory snapshots are preserved
on Armada under:

```text
~/retroid-pocket-backups/rpcs3-darksouls2-warm-crash-20261017-011100+0300
```

## Cumulative update 1.10 installed and tested

RPCS3's official listing and Sony's title manifest both identify one cumulative
1.10 update for BLUS41045. The package is 1,485,944,944 bytes. Sony's published
SHA-1, `1444f1c8916fa507fe5dded5b23da2ad4b854e1f`, matches the package data
excluding its final 32-byte footer; that same digest is embedded in the footer.
The whole-file SHA-1, including the footer, is
`9089969c72a336422e78e5ca07df0e3ee58bf8f4`.

Before installation, the title config and 14 MB initial save directory were
backed up. No `dev_hdd0/game/BLUS41045` update directory existed. RPCS3's native
installer then reported successful installation of BLUS41045 version 01.10 and
precompiled 248 PPU modules. The installed PARAM.SFO independently contains
version 01.10, category GD, title `DARK SOULS II`, and title ID BLUS41045. The
title-specific OpenGL/async config remained byte-for-byte unchanged. The
installer exited normally and ES-DE remained active.

The downloaded 1.4 GB package remains temporarily under
`~/Downloads/rpcs3-updates/` until the launch test is resolved. The pre-update
rollback and post-install evidence are under:

```text
~/retroid-pocket-backups/rpcs3-darksouls2-pre-update-20261017-012518+0300
~/retroid-pocket-backups/rpcs3-darksouls2-update-1.10-20261017-013633+0300
```

Rollback requires moving only `dev_hdd0/game/BLUS41045` out of the active tree
while RPCS3 is closed. Do not remove the separate `BLUS41045_INSTALL` first-run
game data or the `NPUB31358-GAME_000` save directory.

The owner does not classify this or any other current PS3 trial as playable on
Armada yet. Reaching graphics, input, or brief gameplay is progress evidence,
not a playable designation.

The first 1.10 launch began at 01:38:34 local device time. RPCS3 explicitly
found the installed update and selected `APP_VER=01.10`, category GD. The
precompiled PPU cache avoided the former long build. The owner saw the new
pictured loading background followed by the normal loading screen. RPCS3
initialized the intro video/audio path, read update-specific data, and compiled
new SPU and OpenGL programs successfully.

At emulator time 3:10, before useful gameplay, RPCS3 logged:

```text
SIG: Thread terminated due to fatal error: Unknown STOP code: 0x0 (op=0x120000, Out_MBox=empty)
```

The process remained alive but dropped to low activity and retained the frozen
window. About 4.3 GiB system memory was still available, memory pressure was
zero, and the kernel reported no OOM, GPU hang, device loss, or segfault. TERM
was again ignored; killing only the exact RPCS3 core released fullscreen while
ES-DE remained active.

Update 1.10 therefore reproduces the same fatal SPU class as disc 1.00 and does
so earlier in this run (3:10 versus 7:29). It is not a working fix and the title
remains not playable on Armada. Preserve the installed update, current config,
and caches until the next experiment or an explicit rollback decision. The full
1.10 failure evidence is under:

```text
~/retroid-pocket-backups/rpcs3-darksouls2-1.10-fatal-20261017-014211+0300
```
