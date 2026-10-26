# ROM library inventory — 2026-10-14

This is an aggregate inventory of the local staging copy under `ROMs/`. It does
not list the complete game library. ROM images remain excluded by `.gitignore`
and must not be committed.

> Historical-location note (2026-10-17): after this snapshot, the owner moved
> the canonical full collection to `D:\ROMS` to free workspace-drive space.
> The repository-local `ROMs\_inbox` remains an intake folder only. The Retroid
> contains curated deployment subsets and is not the library of record. Counts
> below describe the dated staging snapshot and have not been recomputed for
> `D:\ROMS`.

**Status:** Organized and descriptor-validated on 2026-10-14.

## Current state

- 208 files, 44.41 GiB. The count increased by one because a missing CUE
  descriptor was created; no game-data image was added or removed.
- There are no loose game files in the `ROMs/` root; `_inbox/` remains empty.
- Ten platform labels were detected, or nine platform families if Game Boy and
  Game Boy Color are treated as one family.
- No byte-identical duplicates were found. SHA-256 was calculated only for
  files sharing an identical size, which is sufficient to find exact duplicate
  files without hashing every unique large disc image.

| Platform | Evidence | File count |
|---|---|---:|
| Game Boy | `.gb` | 13 |
| Game Boy Color | `.gbc` | 2 |
| Game Boy Advance | `.gba` | 78 |
| NES | `.nes` | 2 |
| SNES | `.smc`, `.sfc` | 24 |
| Nintendo 64 | `.z64` | 3 |
| Mega Drive / Genesis | ROM header plus `.bin` | 1 |
| PlayStation | `.cue`/`.bin`, `.m3u`, one `.7z` set | See notes below |
| PSP | ISO contents include `PSP_GAME` | 29 |
| PlayStation 2 | ISO contents include `SYSTEM.CNF` | 2 |

The ISO classification was verified from disc contents rather than filenames.

## PlayStation set integrity

- 25 CUE files now exist and reference all 26 PlayStation BIN tracks.
- One valid CUE describes a multi-track/two-BIN game and must remain with both
  referenced files.
- The zero-filled CUE was replaced with a single-track MODE2/2352 descriptor
  for its existing BIN image.
- The stale BIN filename in another CUE was corrected.
- A single-track MODE2/2352 CUE was created for the previously undescribed
  PlayStation BIN image.
- The `.bin` identified by its ROM header as Mega Drive / Genesis was moved to
  `megadrive/` instead of `psx/`.
- Two M3U playlists reference six disc entries; all six references resolve.
- One 7-Zip archive contains a PlayStation CUE plus 30 track BIN files. Its
  full archive test completed successfully. Extraction or CHD conversion is a
  separate decision.

The two original problematic CUE files and the zero-filled live copy are kept
under `backups/rom-organization-2026-10-14/original-cues/`.

## Applied structure

Use ES-DE's conventional system directory names so the organized staging copy
can later be copied directly into Armada's `~/ROMs` tree:

```text
ROMs/
|-- gb/
|-- gbc/
|-- gba/
|-- megadrive/
|-- n64/
|-- nes/
|-- ps2/
|-- psp/
|-- psx/
`-- snes/
```

Move PlayStation CUE, BIN, M3U, and archive files as complete sets. Preserve
relative M3U/CUE references, then validate every descriptor after the move.
The local root was renamed from `ROM/` to `ROMs/` for consistency with Armada.

## Completed controlled operation

1. The owner confirmed this is a copied library with another copy available.
2. The ten platform directories were created.
3. Cartridge ROMs were moved by verified extension/header.
4. The 29 PSP and 2 PS2 images were moved using content-derived classification.
5. Every PlayStation set was moved together with playlist relationships intact.
6. The three PlayStation descriptor anomalies were repaired with originals
   retained in the ignored backup tree.
7. Validation found zero missing CUE references, zero unreferenced PlayStation
   BIN tracks, and zero missing M3U references.
8. The remaining gate is to test one representative game from each platform,
   first locally where applicable and then through the chosen Armada frontend.
