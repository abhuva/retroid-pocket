# Vita3K Armada trial — 2026-10-16

## Scope and result

This was a user-scoped PlayStation Vita feasibility trial on the Retroid Pocket
6 while booted into Armada (Fedora 44, kernel 7.2.3, AArch64). No Android or
system files were changed, and the PS3 images in `ROMs/_inbox` were not touched.

Vita3K reached its Running state with an open-source test game. The measured
working path is the Qt frontend forced to XCB/X11, Vulkan on Turnip, and the
InputPlumber Xbox controller. The owner confirmed that the vitaSnake menu and
game graphics render on the Pocket 6 and that both controls and audio work. A
controller-only clean-exit guard is installed. The owner verified its input
chord; the corrected one-step application close was then verified remotely.
One final owner-observed round trip remains before ES-DE integration.

## Installed components

- Official Vita3K Linux AArch64 AppImage: v0.2.1 build 4187,
  commit `55f88cd17a78ce8af7d753c7c4eb2f709f7d6dbc`.
- AppImage path: `~/Applications/Vita3K-aarch64.AppImage`.
- AppImage SHA-256:
  `011531af1fb5ada29a38849292af4cfb013843a3599b6362359c027520712fc3`.
- VitaFS: `~/.local/share/Vita3K/Vita3K`.
- Configuration: `~/.config/Vita3K/config.yml`.
- Renderer: Vulkan, GPU index 0, observed as `Turnip Adreno (TM) 740`.
- Modules mode: Automatic (`modules-mode: 0`).

All three firmware packages linked by Vita3K were downloaded from Sony's
PlayStation update servers and matched the MD5 value embedded in their Sony
URL before installation:

| Package | Installed content | MD5 |
| --- | --- | --- |
| 3.74 pre-install | `pd0` | `efd1ef6c1cc2fe92e72e9e783e421237` |
| 3.74 main | `vs0` | `f2c7b12fe85496ec88a0391b514d6e3b` |
| font/system data | `sa0` | `8b5f60b56c3da8365b973dba570c53a5` |

The downloaded PUPs remain in `~/.cache/vita3k-firmware-20261016` until the
trial is accepted. The generated pre-firmware configuration is backed up at
`~/retroid-pocket-backups/20261016-vita3k-pre-firmware`.

## Test application and launch path

The inbox contained no Vita archive: its three files were PS3 ISO images. A
small lawful test was therefore taken from the author's GitHub release:

- vitaSnake v1.5, title ID `GRZB00002`, 1,856,878 bytes.
- SHA-256:
  `fa2d5d0443ea6d6cddd72e539c4ed0dbeb5120b39eea6ca48bbe3a34b06191a7`.
- Vita3K's official homebrew database classifies it as Playable.

The VPK installed successfully. The log then observed:

- Vulkan device `Turnip Adreno (TM) 740`;
- one controller, `Xbox Series X Controller`;
- session phase `Launching -> Running`;
- `Game started: vitaSnake (GRZB00002)`;
- initial Vulkan shader generation and game asset reads.

The owner visually confirmed the rendered vitaSnake menu and game graphics,
working controls, and working audio on 2026-10-16. Sustained performance, saves,
and a clean launcher round trip remain open.

Use `~/retroid-pocket-tools/launch-vita3k-game.sh GRZB00002` for the known
working Qt/XCB path. A one-click `Vita3K - vitaSnake Test` launcher is installed
on the KDE desktop and in the application menu. The wrapper remains in the
foreground so it is suitable for later ES-DE integration after the trial is
owner-verified. Its controller exit guard maps Select+Start to a targeted KWin
close request for Vita3K's main window. The first guard test reached Vita3K's
two confirmation dialogs,
which default to No and are not controller-friendly. The disposable test
session then required a forced stop. After backing up `CurrentSettings.ini` to
`~/retroid-pocket-backups/vita3k-exit-confirmation-20261016-204500+0300`, the
native `MainWindow/confirmExitApp` option was set to false. This changes only
the redundant quit prompt; the targeted normal window-close request remains.
The revised helper was then invoked against a running shortcut launch: the
service became inactive, both Vita3K processes exited, and ES-DE remained
running.

The same relaunch exposed Vita3K's automatic `Update Available` dialog. The
working build was deliberately not changed mid-trial. The prompt was dismissed,
`check-for-updates-mode` was changed from startup prompt (`1`) to off (`0`), and
the prior config is backed up at
`~/retroid-pocket-backups/vita3k-update-prompt-20261016-204815+0300`. Updates
remain available as a deliberate, separately backed-up maintenance action.

## Rejected paths

The new SDL frontend is not presently usable on this Armada session:

1. Its default Wayland launch failed because
   `VK_KHR_wayland_surface` was not enabled, then Vita3K dumped core.
2. Forcing `SDL_VIDEODRIVER=x11` created a black window but stalled before
   renderer initialization.
3. The Qt frontend with `QT_QPA_PLATFORM=xcb` initialized Turnip, detected the
   controller, and entered the Running phase in about three seconds.

Do not use the SDL frontend for Pocket 6 Vita launchers until upstream behavior
changes.

## Upstream references

- Vita3K releases: <https://github.com/Vita3K/Vita3K/releases>
- Vita3K quickstart: <https://vita3k.org/quickstart.html>
- Vita3K compatibility database: <https://github.com/Vita3K/compatibility>
- Vita3K homebrew database: <https://github.com/Vita3K/homebrew-compatibility>
- Sony PS Vita system software: <https://www.playstation.com/en-us/support/hardware/psvita/system-software/>
- vitaSnake release: <https://github.com/Grzybojad/vitaSnake/releases/tag/v1.5>

## Rollback

Stop Vita3K first. Removing the desktop/menu launcher and wrapper reverses only
the shortcut. A complete trial rollback additionally removes the AppImage,
Vita3K configuration/cache/data directories, and the two staging directories.
The backup above preserves the original generated configuration. Do not perform
the complete rollback after real games or saves are added without backing them
up separately.
