"""Offline restore drills run against disposable synthetic data only."""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from backup_local import TABLES, create, restore, verify


class BackupTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        media = self.root / "media"
        media.mkdir()
        (media / "photo.webp").write_bytes(b"picture")
        self.db = self.root / "mingri.sqlite3"
        with closing(sqlite3.connect(self.db)) as conn:
            conn.execute("CREATE TABLE django_session (session_key TEXT)")
            conn.execute("INSERT INTO django_session VALUES ('test-only-session')")
            for table in TABLES:
                conn.execute(f"CREATE TABLE {table} (cover TEXT, avatar TEXT, file TEXT)")
            conn.execute("INSERT INTO core_contentitem (cover) VALUES ('photo.webp')")
            conn.commit()

    def test_restored_copy_preserves_media_and_excludes_sessions(self):
        backup = create(self.root)
        copy = self.root / "copy"
        result = restore(backup, copy)
        self.assertEqual(result["references"], 1)
        self.assertEqual(result["files_with_sha256"], 2)
        for path, count in [(self.db, 1), (copy / self.db.name, 0)]:
            with closing(sqlite3.connect(path)) as conn:
                self.assertEqual(conn.execute("SELECT count(*) FROM django_session").fetchone()[0], count)
        with self.assertRaises(FileExistsError):
            restore(backup, copy)

    def test_changed_media_is_rejected_even_in_a_valid_zip(self):
        original = create(self.root)
        changed = self.root / "damaged.zip"
        with ZipFile(original) as source, ZipFile(changed, "x") as target:
            for name in source.namelist():
                target.writestr(name, b"corrupt" if name == "media/photo.webp" else source.read(name))
        with self.assertRaisesRegex(ValueError, "checksum"):
            verify(changed, self.root)

    def test_missing_image_reference_is_detected(self):
        with closing(sqlite3.connect(self.db)) as conn:
            conn.execute("INSERT INTO core_attachment (file) VALUES ('missing.webp')")
            conn.commit()
        with self.assertRaisesRegex(ValueError, "image referenced"):
            verify(create(self.root), self.root)

    def test_missing_gallery_cutout_is_detected(self):
        with closing(sqlite3.connect(self.db)) as conn:
            conn.execute("CREATE TABLE core_characterimage (file TEXT, cutout TEXT)")
            conn.execute("INSERT INTO core_characterimage VALUES ('photo.webp', 'missing.webp')")
            conn.commit()
        with self.assertRaisesRegex(ValueError, "image referenced"):
            verify(create(self.root), self.root)
