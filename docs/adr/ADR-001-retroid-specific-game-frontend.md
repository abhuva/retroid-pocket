# ADR-001: Retroid-specific Linux game frontend

**Status**: Proposed | **Date**: 2026-10-14 | **Participants**: abhuva, Codex

## Context

The Pocket 6 needs a fast, controller-first library browser that can also be
recovered and operated through its touchscreen. It should launch RetroArch and
standalone emulators, group related games across platforms, show local artwork
and metadata, and return to the library after a game exits. It only needs to
serve this device and owner; general distribution is not a requirement.

ES-DE 3.5.0 already provides most library features, but the first Armada test
did not enumerate the integrated controller. Its Linux build also lacks touch
navigation. ES-DE's public Linux source is MIT-licensed, while the mobile
`InputOverlay` implementation referenced by the public code is not included in
the repository as part of the partially closed mobile port. Reusing that exact
implementation in a Linux fork is therefore not an available shortcut.

The visible library is only one part of a frontend. The solution must also own
controller discovery, ROM indexing, emulator command construction, process
lifecycle, focus restoration, logging, and a keyboard-free recovery path.

## Decision

If a self-built frontend is pursued, prototype a small native ARM64 application
using:

- Qt Quick/QML for the fullscreen interface, focus model, animation, direct
  touch, and theming;
- SDL2 in the native layer for controller enumeration and events;
- C++/Qt for filesystem scanning, configuration, safe process launching, and
  restoring the frontend after the emulator exits; and
- SQLite for indexed game metadata, collections, favourites, play history, and
  user overrides. ROMs, BIOS files, saves, and artwork remain ordinary files
  outside the database.

The prototype must first prove one complete vertical slice: show one locally
configured game, navigate to it with the built-in controller, select it by
touch, launch it through RetroArch without a shell command, and regain usable
fullscreen focus when RetroArch exits. No scraper, elaborate theme system, or
bulk library migration should be built before that test passes.

This is a proposed fallback and possible long-term replacement, not a decision
to abandon ES-DE. The next Linux session should first repair and validate the
controller path because that work is required for either frontend.

## Alternatives considered

### Repair stock ES-DE only

This is the shortest route if SDL controller discovery can be fixed. It retains
a mature scanner, metadata scraper, themes, and emulator mappings. Linux touch
would remain absent.

### Maintain an ES-DE Linux fork

This keeps ES-DE's mature library features and adds our own SDL touch handling.
A virtual-button or gesture layer is feasible, but direct tapping and scrolling
would require broader changes to an interface designed around focus navigation.
The closed mobile overlay cannot simply be enabled in the public Linux tree.

### Web UI in Tauri or a kiosk browser

HTML and CSS would make visual iteration and theming easy. A plain browser is
insufficient because it cannot safely launch arbitrary local emulator commands
or reliably supervise them. Tauri supplies a native backend, but Linux adds a
WebKitGTK runtime and controller input would still need a native path to avoid
depending on WebView gamepad behavior.

### Godot frontend

Godot has strong controller, touch, animation, and focus support. It is viable,
but introduces an engine and ARM64 export workflow for an application that is
mostly lists, metadata, settings, and process management.

## Consequences

- (+) Touch and controller behavior can be designed specifically for the
  Pocket 6, including an always-available exit-to-desktop action.
- (+) Cross-platform collections such as all GTA titles become ordinary tags
  or saved queries instead of being constrained by source folders.
- (+) Qt Quick is native and declarative, offers direct touch handling, and is
  already a natural fit for the KDE/Qt Armada environment.
- (+) Emulator configuration stays separate from presentation, so RetroArch
  and standalone emulators remain replaceable.
- (-) We become responsible for scanning, metadata reconciliation, scraper API
  changes, focus restoration, error reporting, and ongoing maintenance.
- (-) A polished replacement is substantially more work than the first
  controller-and-launch prototype.
- (-) A user-specific application will have fewer ready-made themes and
  community-tested emulator mappings than ES-DE.
- (neutral) The design targets Armada Linux on this Pocket 6 first. An Android
  port would be a separate project because Android emulator launching and
  storage permissions use different mechanisms.

## Validation gates

1. ES-DE and a minimal SDL test both see the integrated controller, or the
   InputPlumber/SDL routing failure is understood.
2. The self-built spike runs fullscreen at the Pocket 6 resolution and accepts
   controller and direct touch without a keyboard.
3. RetroArch launches one test title with an argument array, not shell string
   interpolation, and the frontend returns focused after exit.
4. A visible recovery control can exit to KDE even if controller enumeration
   fails.
5. Only after those gates pass: add scanning, metadata, collections, artwork,
   settings, and session startup.

## References

- [ES-DE licensing FAQ](https://gitlab.com/es-de/emulationstation-de/-/blob/master/FAQ.md)
- [ES-DE public input manager](https://gitlab.com/es-de/emulationstation-de/-/blob/master/es-core/src/InputManager.cpp)
- [Qt Quick input handlers](https://doc.qt.io/qt-6/qtquickhandlers-index.html)
- [Qt Quick touch guidance](https://doc.qt.io/qt-6/touchinputexamples.html)

