# RPCS3 Linux ARM64 compatibility screen — 2026-10-16

## Scope and evidence rule

This screen identifies games with first-party RPCS3 evidence on Linux ARM64.
RPCS3's general compatibility database is not operating-system-specific, so a
`Playable` status alone is not proof that a game works on the Pocket 6.

The strongest official evidence currently available is RPCS3's December 2024
Linux ARM64 showcase. All gameplay in its Raspberry Pi 5 video was recorded on
Linux ARM64 on an overclocked Pi 5, generally at a 38% resolution scale (about
272p). The article describes Arch Linux ARM; the video's end card identifies
Manjaro Linux ARM. The accompanying article says several games reached 30 FPS.
This proves boot and gameplay on Linux ARM64, but not completion on Snapdragon
8 Gen 2, Turnip/Vulkan, or the current 2026 RPCS3 build.

Sources:

- https://blog.rpcs3.net/2024/12/09/introducing-rpcs3-for-arm64/
- https://www.youtube.com/watch?v=GWD5B87W3ig
- https://github.com/RPCS3/rpcs3/wiki/Game-Compatibility
- https://github.com/RPCS3/rpcs3/issues/16484
- https://rpcs3.net/compatibility?api=v1

## Officially showcased Linux ARM64 games

| Game shown by RPCS3 | Current general status | Relevant IDs |
| --- | --- | --- |
| God of War HD / God of War: Collection | Playable | NPUA80490; BCUS98229 and other collection regions |
| Catherine | Playable | BLUS30428, BLES01459, BLJM60215; digital regions also listed |
| Naruto: Ultimate Ninja Storm | Playable | BLUS30200, BLES00371 |
| OutRun Online Arcade | Playable | NPEB00073, NPHB00082 |
| Hatsune Miku: Project DIVA F | Playable | BLUS31319, BLJM60527, NPEB01393, NPUB31241 |
| Drakengard 3 | Playable | BLUS31197, BCAS20311, BLJM61043, NPEB01407, NPUB31251 |

The statuses above were rechecked through RPCS3's live compatibility API on
2026-10-16. The API records compatibility by Game ID/media, not by host OS.

## Pocket 6 interpretation

- These six are better native-Armada candidates than a merely `Playable`
  title with no Linux ARM64 report.
- They remain candidates, not guarantees: the official test used a Cortex-A76
  Pi 5 and Mesa V3D/OpenGL, while the Pocket 6 uses ARMv9 Snapdragon 8 Gen 2
  and Turnip/Vulkan.
- Skyrim remains excluded from the next trial because it is only `Ingame` in
  the general database and has now failed three Pocket 6 CPU targets.
- The official ARM64 issue tracker also contains an older, unvalidated Pocket
  6-class Snapdragon 8 Gen 2 report of failures in The Last of Us, Grand Theft
  Auto V, Assassin's Creed IV, and Uncharted 3. Do not select those as the next
  confidence test without newer positive evidence and logs.

## Recommended next trial

If the owner already has a lawful dump, start with **Catherine**. It has direct
official Linux ARM64 gameplay evidence, all listed releases remain `Playable`,
and it gives a clean boot/render/input check without selecting another title
already associated with an ARM64-specific failure report. Preserve the global
RPCS3 settings and use only the official title configuration, if any.
