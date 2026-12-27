"""Create a SQLite backup and verify a restored copy before publishing it."""

import argparse
import os
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory


def open_read_only(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)


def backup_and_verify(source: Path, destination: Path) -> None:
    with TemporaryDirectory(dir=destination.parent) as directory:
        backup = Path(directory) / "backup.db"
        backup.touch(mode=0o600)
        with (
            closing(open_read_only(source)) as db,
            closing(sqlite3.connect(backup)) as snapshot,
        ):
            db.backup(snapshot)

        restored = Path(directory) / "restored.db"
        shutil.copyfile(backup, restored)
        with closing(open_read_only(restored)) as db:
            result = db.execute("PRAGMA integrity_check").fetchall()
            if result != [("ok",)]:
                raise sqlite3.DatabaseError(
                    f"restored copy failed integrity_check: {result}"
                )

        with backup.open("r+b") as file:
            os.fsync(file.fileno())

        for suffix in ("-journal", "-wal", "-shm"):
            sidecar = f"{destination}{suffix}"
            if os.path.lexists(sidecar):
                raise FileExistsError(f"SQLite sidecar already exists: {sidecar}")
        destination.hardlink_to(backup)

    parent_fd = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="existing SQLite database")
    parser.add_argument(
        "destination", type=Path, help="new backup file (must not exist)"
    )
    args = parser.parse_args()
    try:
        backup_and_verify(args.source, args.destination)
    except (OSError, sqlite3.Error) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(f"Verified backup: {args.destination}")


if __name__ == "__main__":
    main()
