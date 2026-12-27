"""Snapshot the local SQLite database and media; restore only into a fresh folder."""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import UTC, datetime
from hashlib import file_digest
import json
from pathlib import Path, PurePosixPath
import shutil
import sqlite3
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"
DATABASE = "mingri.sqlite3"
TABLES = (
    "core_sitesettings", "core_contentitem", "core_animeentry", "core_attachment",
    "core_character", "core_travelplace", "core_postcard", "core_bookmark", "core_externalsyncsnapshot",
)
GALLERY_TABLE = "core_characterimage"


def readonly(path):
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=ON")
    return closing(conn)


def digest(file):
    with file.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def row_counts(db):
    counts = {table: db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in TABLES}
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (GALLERY_TABLE,)).fetchone():
        counts[GALLERY_TABLE] = db.execute("SELECT COUNT(*) FROM core_characterimage").fetchone()[0]
    return counts


def inspect(folder):
    with readonly(folder / DATABASE) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite integrity check failed.")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Broken foreign key in restored database.")
        counts = row_counts(db)
        references = []
        for table, column in (
            ("core_contentitem", "cover"), ("core_attachment", "file"),
            ("core_character", "avatar"), ("core_characterimage", "file"),
            ("core_characterimage", "cutout"),
        ):
            if table in counts:
                references.extend(db.execute(f"SELECT {column} FROM {table} WHERE {column} <> ''").fetchall())
        for (name,) in references:
            media = (folder / "media").resolve()
            picture = (media / name).resolve()
            if not picture.is_relative_to(media) or not picture.is_file():
                raise ValueError("An image referenced by the database is missing.")
    return counts, len(references)


def create(local):
    if not (local / DATABASE).is_file():
        raise FileNotFoundError("No local database to back up.")
    out = local / "backups"
    out.mkdir(mode=0o700, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    target = out / f"mingri-{stamp}.zip"
    with tempfile.TemporaryDirectory(dir=local, prefix="snapshot-") as tmp:
        snapshot = Path(tmp) / DATABASE
        # SQLite's backup API includes committed WAL pages; never copy the live DB file.
        with readonly(local / DATABASE) as source, closing(sqlite3.connect(snapshot)) as dest:
            source.backup(dest)
            # An archive is never a way to resume an old browser session.
            dest.execute("DELETE FROM django_session")
            dest.commit()
            dest.execute("VACUUM")
        files = {DATABASE: snapshot}
        media = local / "media"
        for item in sorted(media.rglob("*")):
            if item.is_symlink() or not item.resolve().is_relative_to(media.resolve()):
                raise ValueError("Media contains a link outside the backup scope.")
            if item.is_file():
                files[item.relative_to(local).as_posix()] = item
        with readonly(snapshot) as db:
            counts = row_counts(db)
        hashes = {name: digest(path) for name, path in files.items()}
        manifest = {"format": 3, "created_at": stamp, "files": hashes,
                    "media_files": len(files) - 1, "tables": counts}
        with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for name, path in files.items():
                archive.write(path, name)
            archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    return target


def safe_name(name):
    path = PurePosixPath(name)
    if (not name or "\\" in name or ":" in name or path.is_absolute() or ".." in path.parts
            or str(path) != name or (name != DATABASE and not name.startswith("media/"))):
        raise ValueError("Invalid archive member.")


def restore(source, destination):
    # A new empty destination is mandatory. Never merge into the live media tree.
    destination.mkdir(mode=0o700, exist_ok=False)
    with zipfile.ZipFile(source) as archive:
        names = archive.namelist()
        if (len(names) != len({name.casefold() for name in names}) or "manifest.json" not in names
                or DATABASE not in names):
            raise ValueError("The archive is incomplete or has duplicate entries.")
        manifest = json.loads(archive.read("manifest.json"))
        files = set(names) - {"manifest.json"}
        modern = manifest.get("format") in (2, 3)
        hashes = manifest["files"] if modern else {DATABASE: manifest["database_sha256"]}
        if (modern and set(hashes) != files) or manifest["media_files"] != len(files) - 1:
            raise ValueError("Archive and manifest disagree.")
        for name in files:
            safe_name(name)
            dest = (destination / name).resolve()
            if not dest.is_relative_to(destination.resolve()):
                raise ValueError("Invalid archive path.")
            dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with archive.open(name) as inc, dest.open("xb") as out:
                shutil.copyfileobj(inc, out)
            if name in hashes and digest(dest) != hashes[name]:
                raise ValueError("Backup checksum mismatch.")
    counts, refs = inspect(destination)
    expected = manifest["tables"] if modern else {t["table"]: t["rows"] for t in manifest["tables"]}
    if manifest.get("format") != 3 and GALLERY_TABLE not in expected:
        counts.pop(GALLERY_TABLE, None)
    if any(counts.get(k) != v for k, v in expected.items()) or (modern and counts != expected):
        raise ValueError("Restored row counts differ from the snapshot.")
    return {"contents": counts["core_contentitem"], "anime": counts["core_animeentry"],
            "attachments": counts["core_attachment"], "media_files": manifest["media_files"],
            "references": refs, "files_with_sha256": len(hashes)}


def verify(source, root):
    with tempfile.TemporaryDirectory(dir=root, prefix="verify-") as tmp:
        return restore(source, Path(tmp) / "restored")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--verify", type=Path, help="Restore and verify a trusted local ZIP in a temporary folder.")
    options.add_argument("--restore-copy", type=Path, help="Keep a verified copy in a new .local/recovery-* folder.")
    args = parser.parse_args()
    LOCAL.mkdir(mode=0o700, exist_ok=True)
    source = args.verify or args.restore_copy or create(LOCAL)
    print("Archive:", source)
    if args.restore_copy:
        target = Path(tempfile.mkdtemp(prefix="recovery-", dir=LOCAL)) / "restored"
        result = restore(source, target)
        print("Restored into a separate directory:", target)
    else:
        result = verify(source, LOCAL)
    print("Verified SQLite integrity, foreign keys, row counts and image references:", result)


if __name__ == "__main__":
    main()
