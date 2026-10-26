# RPCS3 Skyrim rendering boot — 2026-10-16

## Scope and trigger

This was an unintended but monitored launch of Skyrim BLUS30778 v1.09 on the
Retroid Pocket 6 while booted into Armada. The likely trigger was a delayed
synthetic Enter sequence from a temporary Python/XTest helper: KDE had held it
behind a device-control permission prompt, and the owner approved that prompt
after Vita3K had already returned to ES-DE. Skyrim was the selected frontend
entry. This is an inference from the timing; no residual helper process remained
when inspected. Do not use synthetic keyboard injection for future emulator
control.

The active RPCS3 configuration was the restored official ARM64 build and the
normal title override, not either experimental LLVM CPU target. Existing caches
and the installed v1.09 update were preserved.

## Result

This boot progressed substantially farther than the earlier no-RSX stalls:

- At 37.594 seconds, Skyrim opened its autosave warning. The owner confirmed it
  with a controller button.
- At 56.270 seconds, the game began its own `Installing game data` progress
  dialog. This was game-data installation, not RPCS3's initial PPU compilation.
- At 3:09 the game-data dialog closed, followed by trophy loading.
- Skyrim opened `BGS_LOGO.BIK`, started a Bink audio thread and a PS3 audio port,
  submitted RSX programs, and successfully compiled graphics programs.
- The process continued reading data, writing caches/game data, and generating
  RSX work. It was therefore not the previous six-SPU/no-I/O/no-RSX stall.

At 5:20.650, Turnip returned `VK_ERROR_DEVICE_LOST`. RPCS3 classified it as an
unrecoverable Vulkan error and terminated the RSX thread. A 15-second
confirmation sample then showed no new log data, RSX events, or writes. At the
owner's prior instruction, only the Skyrim RPCS3 processes were stopped. RPCS3
again ignored TERM and required KILL; its orphaned AppImage mount helper was
also stopped. ES-DE remained running.

## Interpretation and retained state

Skyrim is no longer accurately described as failing before all graphics. The
restored native configuration can reach game dialogs, install game data, load
trophies, play the Bethesda logo video/audio, and submit real RSX work. The new
observed blocker is a Turnip Vulkan device loss during heavy live SPU/RSX
compilation.

No cache, installed game data, title update, image, or configuration was
removed after this run. A single later retry may therefore start farther ahead
and is the cleanest way to learn whether the device loss is deterministic.
Do not clear these newly populated caches or game data before that decision.

## Unchanged retry

The owner then launched Skyrim again without changing its title configuration,
cache, installed update, or installed game data. RPCS3 reused the preceding
work: the autosave warning appeared at roughly 48 seconds, trophies loaded, and
the Bethesda logo opened without repeating the two-minute game-data install.

The process remained busy and continued producing log, storage, and RSX
activity well beyond the first run's 5:20 device-loss point. No
`VK_ERROR_DEVICE_LOST` or Vulkan wait timeout was recorded. RPCS3 ran for
10:03, cleared its objects, unloaded the ISO, and closed through
`main_window::closeEvent` with `force_quit=0`; ES-DE remained running. This was
a normal close path rather than the prior renderer failure or a forced kill.

The live log repeatedly warned about invalid transform-register indices while
rendering, but continued to advance. The owner watched the complete opening
cutscene, reached interactive gameplay, and verified camera/look controls. The
run was stable until the owner intentionally exited at 10:03.

Performance was somewhat choppy, with the characteristic intermittent music
stutter heard under emulator load, but remained acceptable for this trial. The
owner also observed a frequent grey overlay pattern on objects, apparently more
prominent in shaded areas than in direct sunlight. A shadow-mask problem is a
plausible hypothesis, not a confirmed cause; the repeated transform-register
warnings may or may not be related.

Preserve the current configuration, caches, installed update, and game data.
This retry establishes working opening gameplay, graphics, audio, and controls,
and shows that the first Turnip device loss is not deterministic. Longer-term
stability, performance across later areas, saving/loading, and clean exit
through RPCS3's in-game menu remain unverified.

## Cache-warmed baseline and strict-rendering trial

A later unchanged baseline run continued into gameplay for 10:19. Cache churn
was substantially lower than on the preceding run, although new RSX programs
still appeared when the owner moved into a new scene. No Vulkan device loss or
wait timeout occurred. Controls and gameplay continued to work. The grey
overlay remained strong, used a roughly uniform grey color, and consistently
appeared only on portions of objects that should be shaded.

The next isolated trial retained `Write Color Buffers` and added only:

```yaml
  Strict Rendering Mode: true
```

Startup and gameplay remained stable through 5:42 with no Vulkan device loss or
wait timeout. The same grey overlay appeared in the same shadowed regions with
no owner-visible improvement. Invalid transform-register warnings were absent
during loading/static screens but returned by the thousands once the live scene
was rendering. Strict Rendering Mode is therefore not a useful Pocket 6 Skyrim
workaround and should not be retained merely for this artifact.

After the owner exited normally, the title configuration was restored to the
successful `Write Color Buffers`-only baseline. No cache or game data was
cleared. The pre-trial backup is:

`~/retroid-pocket-backups/rpcs3-skyrim-strict-rendering-20261016-215935+0300`

## MSAA-disabled trial

Private reference photos show that the shaded regions are replaced by
a high-contrast, stippled/posterized mask across unrelated materials, including
skin, cloth, armor, and weapons. Lit regions remain comparatively normal. This
is not ordinary low-resolution shadow dithering and points toward a broken
shadow/depth/MSAA render path rather than a source-texture problem.

An isolated title configuration retained `Write Color Buffers` and added only:

```yaml
  MSAA: Disabled
```

The startup and loading-model graphics appeared normal and remained responsive
to camera input, but the transition into gameplay did not complete. The normal
cache-warmed baseline reached live rendering around 3:16; this trial remained
on the loading screen at 6:52. The final sample showed no meaningful reads, no
new shader compilation, and no Vulkan error. The owner stopped emulation at
7:09.

RPCS3 then deadlocked while joining its RSX/SPU threads and opened its fatal
error reporter: `Stopping emulator took too long. Some thread has probably
deadlocked.` The remaining RPCS3 launcher, core, reporter, and AppImage mount
processes were stopped remotely; ES-DE remained running. The title config was
restored to the `Write Color Buffers`-only baseline without clearing cache or
game data. The backup and retained test log are under:

`~/retroid-pocket-backups/rpcs3-skyrim-msaa-disabled-20261016-221104+0300`

Do not retain or repeat MSAA Disabled on the Vulkan baseline. It did not reach
the scene needed to assess the original artifact and introduced a severe
loading/shutdown regression. This result predates the OpenGL renderer change
and does not establish how MSAA Disabled behaves with the current OpenGL and
non-interpreter baseline.

## Write-depth-buffer trial

A final isolated title configuration retained `Write Color Buffers` and added
only:

```yaml
  Write Depth Buffer: true
```

Startup initially looked healthy. The Bethesda logo completed at roughly the
same point as the baseline, and the interactive loading screen rendered and
finished. The following black transition never produced the live scene,
although music continued. The cache-warmed baseline had reached live rendering
around 3:16; this run was still black at 5:35. RPCS3 read no additional game
data between 3:50 and 5:35, its resident-memory and thread counts stopped
changing, and there was no Vulkan device loss or wait timeout.

The owner stopped emulation after the extended black screen. RPCS3 again could
not complete shutdown and opened its terminate-process window. At 6:50 the
core process remained alive with only 18 threads, so its log was preserved and
that exact process was killed remotely. ES-DE remained running.

The title configuration was restored and hash-verified against the pre-test
`Write Color Buffers`-only file. Caches and game data were not changed. The
rollback and retained failed-run log are under:

`~/retroid-pocket-backups/rpcs3-skyrim-write-depth-20261016-222053+0300`

Do not retain or repeat Write Depth Buffer on the Vulkan baseline. It did not
reach the scene needed for an artifact comparison and introduced a black-screen,
loading, and shutdown regression similar to the MSAA-disabled trial. This result
predates the OpenGL renderer change and does not establish how Write Depth
Buffer behaves with the current OpenGL and non-interpreter baseline.

## OpenGL renderer comparison

The final renderer A/B retained `Write Color Buffers` and changed only the
Skyrim title renderer from Vulkan to OpenGL. RPCS3 created a native Mesa context
on `FD740 (freedreno)`, reporting OpenGL 4.6 with Mesa 26.2.2. It reached
gameplay at approximately the normal cache-warmed time. The owner confirmed
that the conspicuous grey/stippled mask was clearly gone in the same shaded
scene. This isolates the visual corruption to the Vulkan/Turnip rendering path
on this device rather than Skyrim's source textures or a backend-independent
RPCS3 error.

The first OpenGL load had heavy temporary music stutter while new graphics work
was prepared. The OpenGL surface also left KDE's bottom panel and parts of the
desktop visible and interactive. Clicking the panel merely moved focus to a
different program; switching back showed that Skyrim had continued rendering
normally. The run was ended at 5:22 and RPCS3 followed its normal ISO unload and
window-close path; no force kill was required and ES-DE remained running.

The log recorded 56 shader compilation failures and 169 linkage failures
because freedreno does not expose `GL_ARB_bindless_texture`; RPCS3 explicitly
fell back from the shader interpreter to its asynchronous recompiler. Those
counts stopped increasing before gameplay, no RSX thread terminated, and no
device loss occurred.

The pre-test Vulkan configuration and retained OpenGL log are under:

`~/retroid-pocket-backups/rpcs3-skyrim-opengl-20261016-224213+0300`

OpenGL remains configured for Skyrim. A first title-specific fullscreen attempt
temporarily loaded a KWin presentation helper before RPCS3. The panel was no
longer reported as a problem, but Skyrim then remained on its normal interactive
loading screen through 8:27 instead of completing the transition in seconds.
It performed no reads in the final sample, ignored TERM, and required killing
only its exact process; ES-DE remained running. The retained failed-run log is
under:

`~/retroid-pocket-backups/rpcs3-skyrim-fullscreen-20261016-225046+0300`

The successful unmodified OpenGL run logged an initial 853x480 16:9 window. The
KWin-helper run logged 853x406 before OpenGL initialized. The helper was removed.
The replacement keeps RPCS3's own `--fullscreen` request but launches only
Skyrim through Qt/XCB instead of native Wayland; Terraria remains on Wayland.
The displaced helper and wrapper are recoverable under:

`~/retroid-pocket-backups/rpcs3-skyrim-xcb-20261016-230713+0300`

XCB immediately produced proper fullscreen presentation, but its first run
reused the 212-file OpenGL pipeline cache created by the earlier successful
Wayland run and stalled on the same interactive loading screen. It logged the
same 853x406 initial geometry as the KWin-helper run. This disproves the earlier
geometry hypothesis and shows that neither XCB nor the removed helper uniquely
caused the loading failure. The process again ignored TERM and required killing
only its exact core process. Its retained log is:

`~/retroid-pocket-backups/rpcs3-skyrim-xcb-20261016-230713+0300/RPCS3-opengl-xcb-stalled-load.log`

## OpenGL pipeline cache and shader-mode isolation

The next run moved, rather than deleted, only Skyrim's 212 OpenGL pipeline files.
With an empty OpenGL pipeline directory, the title reached gameplay and rebuilt
the cache. At emulator time 4:17, after reaching 212 pipeline files, worker
`RSX.W2` segfaulted while adding new graphics programs and RPCS3 froze. The log
also showed that the effective default shader mode was `Async Recompiler with
Shader Interpreter`. Freedreno lacks the required `GL_ARB_bindless_texture`, so
RPCS3 had already emitted repeated interpreter compilation/link failures before
falling back to its async recompiler. The failed rebuilt cache and crash log are
preserved under:

`~/retroid-pocket-backups/rpcs3-skyrim-opengl-cache-rebuild-crash-20261016-232938+0300`

RPCS3 v0.0.43-20311's accepted non-interpreter enum is exactly `Async Recompiler
(multi-threaded)`, as defined by the source for the installed commit. The older
`Async Shader Recompiler` spelling was rejected and silently fell back to the
default, so that six-second attempt was stopped before it generated any pipeline
files. The source mapping is in
[system_config_types.cpp](https://github.com/RPCS3/rpcs3/blob/17543d27/rpcs3/Emu/system_config_types.cpp#L518-L527).

The successful isolated configuration is now:

```yaml
Video:
  Renderer: OpenGL
  Shader Mode: Async Recompiler (multi-threaded)
  Write Color Buffers: true
```

That run logged zero bindless/interpreter failures, zero RSX segfaults, and zero
frozen-emulation markers. It passed the former 4:17 crash point, played through
the complete intro and dragon sequence into the second loading screen, and
remained playable. Heavy action caused noticeable stutter and a brief visual
artifact, consistent with first-seen shaders being compiled asynchronously;
the persistent Vulkan grey/stippled mask did not return. The owner exited
normally, RPCS3 returned cleanly to ES-DE, and the completed run had generated
502 OpenGL pipeline files. The exact successful config, log, and pipeline cache
snapshot are preserved under:

`~/retroid-pocket-backups/rpcs3-skyrim-opengl-async-success-20261016-235003+0300`

The active successful cache was intentionally retained for a warm-cache launch
shortly after midnight on 2026-10-17. RPCS3 loaded all 502 existing pipelines
with the intended shader mode and produced no bindless failures, RSX segfaults,
or frozen-emulation markers. Startup, loading, gameplay, and the final return to
ES-DE were all smooth and clean. The run compiled additional first-seen scene
pipelines, expanding the active cache to 621 files.

The owner still observed short-lived missing-shader/fallback output while new
shaders compiled. A separate subtle defect remains: tiny white speckles are most
visible in dark areas that previously showed the severe Vulkan grey mask. The
speckles are much less intrusive, and their exact cause is not established;
possible depth or antialiasing involvement is only an owner hypothesis. The
earlier `MSAA: Disabled` and `Write Depth Buffer: true` failures occurred on
Vulkan, before the working OpenGL path was discovered, so they cannot rule out
carefully isolated OpenGL retests. The warm-run config, complete log, and
expanded cache snapshot are preserved under:

`~/retroid-pocket-backups/rpcs3-skyrim-opengl-warm-success-20261017-001558+0300`

This OpenGL/XCB/non-interpreter configuration is the current stable baseline.
