from __future__ import annotations

import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest import mock

import server


MEDIA_PATH = "ES-DE/downloaded_media/test/covers/example.png"


class InspectorStateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.cache = self.root / ".cache"
        self.catalog_cache = self.cache / "catalog.json"
        self.media_cache = self.cache / "media"
        self.library_cache = self.cache / "library-index.json"
        self.collections_manifest = self.root / "collections.json"
        self.patches = [
            mock.patch.object(server, "CACHE", self.cache),
            mock.patch.object(server, "CATALOG_CACHE", self.catalog_cache),
            mock.patch.object(server, "MEDIA_CACHE", self.media_cache),
            mock.patch.object(server, "LIBRARY_CACHE", self.library_cache),
            mock.patch.object(server, "COLLECTIONS_MANIFEST", self.collections_manifest),
        ]
        for patcher in self.patches:
            patcher.start()

    def tearDown(self) -> None:
        for patcher in reversed(self.patches):
            patcher.stop()
        self.temporary.cleanup()

    @staticmethod
    def record(content: bytes = b"image", mtime_ns: int = 123) -> dict:
        return {"path": MEDIA_PATH, "size": len(content), "mtimeNs": mtime_ns}

    @staticmethod
    def catalog(revision: str = "revision") -> dict:
        return {
            "mediaRevision": revision,
            "games": [{"id": "test/game", "media": {"covers": MEDIA_PATH}}],
        }

    def write_snapshot(self, catalog: dict, records: list[dict]) -> None:
        self.cache.mkdir(parents=True)
        self.catalog_cache.write_text(
            json.dumps({
                "schemaVersion": server.SNAPSHOT_SCHEMA_VERSION,
                "catalog": catalog,
                "mediaFiles": records,
            }),
            encoding="utf-8",
        )

    def write_media(self, record: dict, content: bytes) -> Path:
        self.media_cache.mkdir(parents=True, exist_ok=True)
        target = server.InspectorState.media_cache_path(record)
        target.write_bytes(content)
        return target

    @staticmethod
    def archive(content: bytes) -> bytes:
        output = io.BytesIO()
        with tarfile.open(fileobj=output, mode="w") as archive:
            info = tarfile.TarInfo("0")
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))
        return output.getvalue()

    def test_media_is_served_locally_without_ssh(self) -> None:
        content = b"local image"
        record = self.record(content)
        self.write_snapshot(self.catalog(), [record])
        target = self.write_media(record, content)
        state = server.InspectorState("unused")
        state.ssh_python = mock.Mock(side_effect=AssertionError("SSH must not be used"))

        actual, mime = state.media(MEDIA_PATH)

        self.assertEqual(target, actual)
        self.assertEqual("image/png", mime)
        state.ssh_python.assert_not_called()

    def test_unchanged_refresh_transfers_no_media(self) -> None:
        content = b"unchanged image"
        record = self.record(content)
        remote = {**self.catalog(), "mediaFiles": [record]}
        self.write_snapshot(self.catalog(), [record])
        self.write_media(record, content)
        state = server.InspectorState("unused")
        state.ssh_python = mock.Mock(return_value=json.dumps(remote))

        catalog, sync = state.refresh()

        self.assertEqual("revision", catalog["mediaRevision"])
        self.assertEqual(0, sync["downloadedFiles"])
        self.assertEqual(0, sync["downloadedBytes"])
        self.assertEqual(1, state.ssh_python.call_count)

    def test_first_sync_reuses_matching_legacy_cache_file(self) -> None:
        content = b"legacy image"
        record = self.record(content)
        remote = {**self.catalog(), "mediaFiles": [record]}
        self.cache.mkdir(parents=True)
        self.catalog_cache.write_text(json.dumps(self.catalog()), encoding="utf-8")
        self.media_cache.mkdir()
        legacy = server.InspectorState.legacy_media_cache_path(MEDIA_PATH)
        legacy.write_bytes(content)
        state = server.InspectorState("unused")
        state.ssh_python = mock.Mock(return_value=json.dumps(remote))

        _, sync = state.refresh()

        self.assertEqual(1, sync["reusedLegacyFiles"])
        self.assertEqual(0, sync["downloadedFiles"])
        local_media, _ = state.media(MEDIA_PATH)
        self.assertEqual(content, local_media.read_bytes())
        self.assertEqual(1, state.ssh_python.call_count)

    def test_media_archive_is_size_checked_and_installed(self) -> None:
        content = b"new image bytes"
        record = self.record(content, mtime_ns=456)
        state = server.InspectorState("unused")
        state.ssh_python = mock.Mock(return_value=self.archive(content))
        self.media_cache.mkdir(parents=True)

        state.fetch_media_batch([record])

        self.assertEqual(
            content,
            server.InspectorState.media_cache_path(record).read_bytes(),
        )

    def test_changed_refresh_activates_complete_new_snapshot(self) -> None:
        old_content = b"old image"
        old_record = self.record(old_content, mtime_ns=100)
        self.write_snapshot(self.catalog("old"), [old_record])
        old_media = self.write_media(old_record, old_content)

        new_content = b"new image"
        new_record = self.record(new_content, mtime_ns=200)
        remote = {**self.catalog("new"), "mediaFiles": [new_record]}
        state = server.InspectorState("unused")
        state.ssh_python = mock.Mock(side_effect=[
            json.dumps(remote),
            self.archive(new_content),
        ])

        catalog, sync = state.refresh()

        self.assertEqual("new", catalog["mediaRevision"])
        self.assertTrue(state.mirror_complete)
        self.assertEqual(1, sync["downloadedFiles"])
        self.assertEqual(len(new_content), sync["downloadedBytes"])
        new_media, _ = state.media(MEDIA_PATH)
        self.assertEqual(new_content, new_media.read_bytes())
        self.assertFalse(old_media.exists())
        persisted = json.loads(self.catalog_cache.read_text(encoding="utf-8"))
        self.assertEqual(server.SNAPSHOT_SCHEMA_VERSION, persisted["schemaVersion"])
        self.assertEqual("new", persisted["catalog"]["mediaRevision"])

    def test_failed_refresh_preserves_previous_snapshot(self) -> None:
        old_content = b"old image"
        old_record = self.record(old_content, mtime_ns=100)
        old_catalog = self.catalog("old")
        self.write_snapshot(old_catalog, [old_record])
        old_media = self.write_media(old_record, old_content)
        original_snapshot = self.catalog_cache.read_bytes()

        new_content = b"new image"
        new_record = self.record(new_content, mtime_ns=200)
        remote = {**self.catalog("new"), "mediaFiles": [new_record]}
        state = server.InspectorState("unused")
        state.ssh_python = mock.Mock(side_effect=[
            json.dumps(remote),
            server.InspectorError("simulated transfer failure"),
        ])

        with self.assertRaisesRegex(server.InspectorError, "simulated transfer failure"):
            state.refresh()

        self.assertEqual("old", state.catalog["mediaRevision"])
        self.assertEqual(original_snapshot, self.catalog_cache.read_bytes())
        self.assertEqual(old_content, old_media.read_bytes())

    def test_comparison_matches_renamed_content_and_classifies_differences(self) -> None:
        state = server.InspectorState("unused", self.root / "canonical")
        state.catalog = {
            "games": [
                {"path": "gba/Working Name.gba", "system": "gba", "name": "Working Name"},
                {"path": "ps3/Device Trial.iso", "system": "ps3", "name": "Device Trial"},
            ],
        }
        canonical = [
            {"path": "gba/Canonical Name.gba", "system": "gba", "size": 10, "mtimeNs": 1, "sha256": "a" * 64},
            {"path": "gba/Not Deployed.gba", "system": "gba", "size": 20, "mtimeNs": 2, "sha256": "b" * 64},
            {"path": "gbc/Different.gbc", "system": "gbc", "size": 30, "mtimeNs": 3, "sha256": "c" * 64},
        ]
        armada = [
            {"path": "gba/Working Name.gba", "system": "gba", "size": 10, "mtimeNs": 4, "sha256": "a" * 64},
            {"path": "gbc/Different.gbc", "system": "gbc", "size": 30, "mtimeNs": 5, "sha256": "d" * 64},
            {"path": "ps3/Device Trial.iso", "system": "ps3", "size": 40, "mtimeNs": 6, "sha256": "e" * 64},
        ]

        comparison = state.build_comparison(canonical, armada)

        self.assertEqual({
            "deployed": 1,
            "not-deployed": 1,
            "missing-canonical": 1,
            "content-differs": 1,
        }, comparison["counts"])
        deployed = next(entry for entry in comparison["entries"] if entry["status"] == "deployed")
        self.assertEqual("gba/Canonical Name.gba", deployed["canonical"]["path"])
        self.assertEqual("gba/Working Name.gba", deployed["armada"]["path"])
        missing = next(entry for entry in comparison["entries"] if entry["status"] == "missing-canonical")
        self.assertEqual("manual", missing["management"]["mode"])
        self.assertEqual([], missing["management"]["actions"])

    def test_public_comparison_does_not_expose_hash_cache_fields(self) -> None:
        record = {"path": MEDIA_PATH.replace("ES-DE/downloaded_media/test/covers/", "gba/"), "system": "gba", "size": 5, "mtimeNs": 123, "sha256": "f" * 64}
        state = server.InspectorState("unused", self.root / "canonical")
        comparison = state.build_comparison([record], [dict(record)])

        public = state.public_comparison(comparison)

        self.assertNotIn("sha256", public["entries"][0]["canonical"])
        self.assertNotIn("mtimeNs", public["entries"][0]["armada"])
        self.assertIn("sha256", comparison["entries"][0]["canonical"])

    def test_canonical_inventory_keeps_megadrive_bin_but_excludes_psx_track_bin(self) -> None:
        canonical = self.root / "canonical"
        (canonical / "megadrive").mkdir(parents=True)
        (canonical / "megadrive" / "game.bin").write_bytes(b"megadrive")
        (canonical / "psx").mkdir()
        (canonical / "psx" / "track.bin").write_bytes(b"track")
        state = server.InspectorState("unused", canonical)

        records = state.canonical_inventory()

        self.assertEqual(["megadrive/game.bin"], [record["path"] for record in records])

    def test_mutations_require_opt_in_and_stable_platform_action(self) -> None:
        record = {"path": "gba/game.gba", "system": "gba", "size": 5, "mtimeNs": 123, "sha256": "f" * 64}
        state = server.InspectorState("unused", self.root / "canonical", False)
        state.library_comparison = state.build_comparison([record], [dict(record)])
        entry_id = state.library_comparison["entries"][0]["id"]

        with self.assertRaisesRegex(server.InspectorError, "EnableLibraryChanges"):
            state.comparison_entry(entry_id, "remove")

        state.changes_enabled = True
        entry = state.comparison_entry(entry_id, "remove")
        self.assertEqual("automatic", entry["management"]["mode"])
        self.assertTrue(state.library_payload()["sessionToken"])

    def test_complex_platform_never_exposes_automatic_action(self) -> None:
        record = {"path": "ps3/trial.iso", "system": "ps3", "size": 5, "mtimeNs": 123, "sha256": "f" * 64}
        state = server.InspectorState("unused", self.root / "canonical", True)
        state.library_comparison = state.build_comparison([], [record])
        entry = state.library_comparison["entries"][0]

        self.assertEqual("manual", entry["management"]["mode"])
        self.assertEqual([], entry["management"]["actions"])
        with self.assertRaisesRegex(server.InspectorError, "manual workflow"):
            state.comparison_entry(entry["id"], "download")

    def test_first_refresh_seeds_manual_manifest_from_device_collections(self) -> None:
        game = {
            "id": "gba/example.gba",
            "path": "gba/example.gba",
            "categories": ["Favorites"],
            "media": {},
        }
        remote = {
            "mediaRevision": "revision",
            "mediaFiles": [],
            "categories": [{"name": "Favorites", "count": 1}],
            "games": [game],
            "diagnostics": {"membershipCount": 1, "uncategorized": []},
        }
        state = server.InspectorState("unused")
        state.ssh_python = mock.Mock(return_value=json.dumps(remote))

        state.refresh()

        manifest = json.loads(self.collections_manifest.read_text(encoding="utf-8"))
        self.assertNotIn("seedFromDevice", manifest)
        self.assertEqual("Favorites", manifest["collections"][0]["name"])
        self.assertEqual(
            [server.collection_key("gba/example.gba")],
            manifest["collections"][0]["games"],
        )

    def test_browser_catalog_previews_local_manual_membership(self) -> None:
        state = server.InspectorState("unused")
        state.catalog = {
            "categories": [{"name": "Device collection", "count": 1}],
            "games": [
                {"id": "gba/example.gba", "categories": ["Device collection"]},
                {"id": "gb/other.gb", "categories": []},
            ],
            "diagnostics": {"membershipCount": 1, "uncategorized": ["gb/other.gb"]},
        }
        state.write_collection_manifest({
            "schemaVersion": server.COLLECTIONS_SCHEMA_VERSION,
            "collections": [{
                "name": "My collection",
                "games": [server.collection_key("gb/other.gb")],
            }],
        })

        catalog = state.browser_catalog()

        self.assertEqual([{"name": "My collection", "count": 1}], catalog["categories"])
        self.assertEqual([], catalog["games"][0]["categories"])
        self.assertEqual(["My collection"], catalog["games"][1]["categories"])
        self.assertEqual(["gba/example.gba"], catalog["diagnostics"]["uncategorized"])

    def test_manual_manifest_rejects_duplicate_collection_names(self) -> None:
        with self.assertRaisesRegex(server.InspectorError, "unique"):
            server.InspectorState.normalize_collection_manifest({
                "schemaVersion": server.COLLECTIONS_SCHEMA_VERSION,
                "collections": [
                    {"name": "Action", "games": []},
                    {"name": "action", "games": []},
                ],
            })

    def test_publish_refuses_unresolved_manual_membership(self) -> None:
        state = server.InspectorState("unused")
        state.catalog = {"categories": [], "games": [], "diagnostics": {}}
        state.write_collection_manifest({
            "schemaVersion": server.COLLECTIONS_SCHEMA_VERSION,
            "collections": [{"name": "Test", "games": ["a" * 64]}],
        })

        with self.assertRaisesRegex(server.InspectorError, "unresolved"):
            state.publish_collections(True)

    def test_publish_resolves_manual_keys_then_refreshes_device_state(self) -> None:
        game = {
            "id": "gba/example.gba",
            "path": "gba/example.gba",
            "categories": ["Manual"],
            "media": {},
        }
        state = server.InspectorState("unused")
        state.catalog = {
            "categories": [{"name": "Manual", "count": 1}],
            "games": [game],
            "diagnostics": {"membershipCount": 1, "uncategorized": []},
        }
        state.write_collection_manifest({
            "schemaVersion": server.COLLECTIONS_SCHEMA_VERSION,
            "collections": [{
                "name": "Manual",
                "games": [server.collection_key(game["id"])],
            }],
        })
        refreshed = {
            **state.catalog,
            "mediaFiles": [],
            "mediaRevision": "published",
        }
        state.ssh_python = mock.Mock(side_effect=[
            json.dumps({
                "backup": "/var/home/armada/retroid-pocket-backups/test",
                "collections": 1,
                "memberships": 1,
            }),
            json.dumps(refreshed),
        ])

        result = state.publish_collections(True)

        self.assertIn("Published 1 collections and 1 memberships", result["message"])
        self.assertTrue(result["collections"]["inSync"])
        self.assertEqual(2, state.ssh_python.call_count)
        publish_script = state.ssh_python.call_args_list[0].args[0]
        self.assertIn('(\"string\", \"CollectionSystemsAuto\", \"favorites,recent\")', publish_script)


if __name__ == "__main__":
    unittest.main()
