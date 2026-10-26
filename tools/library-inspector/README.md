# Armada library inspector

A localhost dashboard for the installed ES-DE library and its relationship to
the canonical `D:\ROMS` collection. Normal browsing and comparison-cache reads
are local. Device refreshes are read-only. Manual collection editing is local
until the owner chooses the separate **Publish to Armada** action; verified ROM
deployment changes remain disabled unless explicitly enabled at startup.

Start it from PowerShell:

```powershell
.\tools\library-inspector\start.ps1
```

If PowerShell is already inside `tools\library-inspector`, use `./start.ps1`.

The dashboard opens at <http://127.0.0.1:8765/> and immediately uses the last
successful local snapshot. Normal browsing never connects to Armada.

Use the **Settings** button beside **Refresh from device** to choose the card
artwork: **All** (the combined image), **Boxart**, **Screenshot**, or **Title**.
Boxart cards use a portrait image area without cropping; the other modes use a
landscape area. The preference is stored only in the current browser.

## Manual collection workflow

For everyday edits, work directly in the normal library view:

- drag a game card onto a collection in the sidebar to add it;
- open a game while browsing a collection and choose **Remove from this
  collection** in its detail panel;
- use **Undo** in the confirmation message to reverse either action.

The removal action is intentionally absent from **All games**, Favorites, and
diagnostic views because none of those represents a collection membership.
**Favorites** fills itself from ES-DE's favorite flag. **Last played** contains
up to the 20 most recently launched games and always sorts newest first. These
automatic collections do not appear in **Manage collections** and are not
stored in the manual manifest.

Open **Manage collections** in the sidebar for structural and bulk work. The
local draft starts as an exact import of the device's current custom
collections. Later device refreshes do not overwrite an edited draft; they
only update the comparison and game/media snapshot. From this page you can:

- create, rename, reorder, or delete collections;
- add or remove individual games with checkboxes;
- search and filter the membership list by platform;
- browse the draft through the normal collection sidebar before publishing.

**Discard draft** restores the most recently refreshed Armada collection state
without writing to the device.

Edits are written immediately to the tracked
`scripts/armada/esde-collections.json` manifest. Game membership is represented
by opaque SHA-256 keys instead of private filenames. The ignored device snapshot
resolves those keys to game metadata for display and to device-relative paths
only during publishing. The former title/genre rules are no longer used.

Local edits never contact Armada. **Publish to Armada** is the only collection
write path. It requires explicit confirmation, verifies the target is a Retroid
Pocket 6, refuses to run while ES-DE is open, backs up the current settings and
collection files under `~/retroid-pocket-backups`, installs the complete manual
draft, validates it, and refreshes the local snapshot. A failed validation or
unresolved membership blocks publishing.

**Refresh from device** retains its original one-way meaning: it updates the
local snapshot and artwork mirror from Armada. It never publishes the draft.

## Library comparison and deployment

Open **Library sync** in the sidebar and press **Compare libraries** to refresh
Armada, scan `D:\ROMS`, and compare logical games by platform, size, and
SHA-256. The first pass reads both complete libraries and can take several
minutes. Hashes are cached by path, size, and modification time, so unchanged
files are not rehashed later. The ignored cache can contain private filenames
and hashes.

The comparison statuses are:

- **Missing from canonical**: present on Armada, but no exact canonical match
  exists in `D:\ROMS`. This is the primary discrepancy condition.
- **Not deployed**: present in the canonical library but not on Armada. This is
  normal for a curated deployment and is not treated as missing.
- **Content differs**: the same relative path exists on both sides with
  different content.
- **Deployed**: an exact content match exists on both sides, even if the
  filenames differ.

Automatic file operations are deliberately limited to the confirmed
single-file systems GB, GBC, GBA, NES, SNES, Mega Drive, and N64. PSX, PSP,
PS2, PS3, and other complex sources are comparison-only and display **Manual
workflow required**. They may need companion files, emulator configuration,
metadata, artwork, or path-specific launch integration.

To enable the stable-platform operation buttons for one server session:

```powershell
.\tools\library-inspector\start.ps1 -EnableLibraryChanges
```

**Deploy** uses an atomic temporary upload and verifies the resulting Armada
file with SHA-256. **Download** copies an Armada-only file to
`ROMs\_inbox\from-armada` and verifies it; it never promotes a file directly
into `D:\ROMS`. **Remove from Armada** is offered only when an exact verified
canonical recovery copy exists. It requires explicit confirmation and ES-DE
must be closed. File operations do not silently rewrite ES-DE metadata or
collections; the dashboard clearly notes when a frontend refresh or a manual
coding-agent workflow is still required.

Press **Refresh from device** after changing metadata or artwork outside the
inspector. A successful collection publish refreshes automatically.
Refresh reads the live library over the saved SSH host and synchronizes all
referenced covers, screenshots, miximages, and marquees into the local mirror.
Only added or changed files are transferred after the first complete sync. The
new snapshot is activated only after every referenced file has arrived and
passed a size check; an interrupted refresh leaves the previous snapshot
usable. This refresh operation remains read-only.

To perform that synchronization before opening the browser instead:

```powershell
.\tools\library-inspector\start.ps1 -RefreshOnStart
```

The versioned snapshot and full-resolution artwork mirror live under `.cache/`
along with the ignored library hash/comparison cache, and are excluded from
Git. The server listens only on `127.0.0.1` by default. Use `-CanonicalRoot`
only when intentionally comparing another canonical root.
