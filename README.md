# Retroid Pocket 6

Device notes, setup scripts and a local game library inspector for a
Retroid Pocket 6 running Armada Linux alongside stock Android. The scripts
target one handheld configuration and can change files on a device.

## Where to start

- [Emulator profiles and recovery](emulator-profiles-2026-12-21.md) covers the December 21 display and compatibility changes.
- [Emulator update](emulator-update-2026-12-21.md) records the verified builds and launch tests.

- [Workspace guide](readme.txt) covers the everyday workflow.
- [Armada scripts](scripts/armada/README.md) lists installation steps and rollback procedures.
- [Library inspector](tools/library-inspector/README.md) explains the PC tools.
- [Architecture](architecture.md) describes the device layout and integration choices.

Check the dated observations before using an installer. Back up your profiles
and saves first. Supply your own game files, firmware and connection settings.
This public history excludes private feedback, photographs and local backups.

## Checks

Run `python3 -m unittest discover -s tools/library-inspector -p test_server.py`
from the repository root. GitHub Actions also checks shell and Python syntax,
collections and XML assets without connecting to a handheld.

## License

Original project material is licensed under
[Creative Commons Attribution-ShareAlike 4.0 International](https://creativecommons.org/licenses/by-sa/4.0/).
See [LICENSE](LICENSE) and [attribution and third-party notices](NOTICE.md).
