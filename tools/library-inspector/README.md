# Armada library inspector

A small local-only, read-only dashboard for the installed ES-DE library. It
reads the active gamelists and custom collection files over the saved SSH host,
then shows categories, memberships, favorites, metadata and artwork without
launching games or copying ROMs.

Start it from PowerShell while Armada is booted and reachable:

```powershell
.\tools\library-inspector\start.ps1
```

The dashboard opens at <http://127.0.0.1:8765/>. Press **Refresh from device**
after changing metadata or regenerating collections. The refresh is read-only
on Armada and normally transfers less than one megabyte. Artwork is fetched
only when it becomes visible and is cached locally.

If Armada is offline, reuse the last successful snapshot:

```powershell
.\tools\library-inspector\start.ps1 -UseCachedSnapshot
```

The snapshot and artwork cache live under `.cache/` and are excluded from Git.
The server listens only on `127.0.0.1` by default.
