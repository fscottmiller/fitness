"""Exercise SQLite backup and restore verification through the script's CLI."""

import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "backup_db.py"


def run_backup(source: Path, destination: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(source), str(destination)],
        capture_output=True,
        check=False,
        text=True,
        timeout=10,
    )


def test_backs_up_committed_wal_data(tmp_path: Path) -> None:
    source = tmp_path / "live #1?.db"
    destination = tmp_path / "backup.db"
    with closing(sqlite3.connect(source)) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA wal_autocheckpoint=0")
        db.execute("CREATE TABLE workouts (name TEXT)")
        db.execute("INSERT INTO workouts VALUES ('squat')")
        db.commit()
        db.execute("INSERT INTO workouts VALUES ('uncommitted')")

        result = run_backup(source, destination)

        assert result.returncode == 0, result.stderr
        assert "Verified backup" in result.stdout
        assert not (tmp_path / "backup.db-wal").exists()
        with closing(sqlite3.connect(destination)) as backup:
            assert backup.execute("SELECT name FROM workouts").fetchall() == [
                ("squat",)
            ]


def test_backs_up_empty_database(tmp_path: Path) -> None:
    source = tmp_path / "empty.db"
    source.touch()
    destination = tmp_path / "backup.db"

    result = run_backup(source, destination)

    assert result.returncode == 0, result.stderr
    with closing(sqlite3.connect(destination)) as backup:
        assert backup.execute("SELECT name FROM sqlite_schema").fetchall() == []


def test_missing_source_does_not_create_files(tmp_path: Path) -> None:
    result = run_backup(tmp_path / "missing.db", tmp_path / "backup.db")

    assert result.returncode == 1
    assert "unable to open database file" in result.stderr
    assert list(tmp_path.iterdir()) == []


def test_failed_integrity_check_does_not_publish_backup(tmp_path: Path) -> None:
    source = tmp_path / "invalid.db"
    with closing(sqlite3.connect(source)) as db:
        db.executescript(
            """
            CREATE TABLE workouts (reps INTEGER, sets INTEGER);
            INSERT INTO workouts VALUES (1, 2);
            CREATE INDEX workout_idx ON workouts (reps);
            PRAGMA writable_schema=ON;
            UPDATE sqlite_schema SET sql='CREATE INDEX workout_idx ON workouts (sets)'
            WHERE name='workout_idx';
            """
        )

    result = run_backup(source, tmp_path / "backup.db")

    assert result.returncode == 1
    assert "restored copy failed integrity_check" in result.stderr
    assert list(tmp_path.iterdir()) == [source]


def test_does_not_overwrite_existing_destination(tmp_path: Path) -> None:
    source = tmp_path / "source.db"
    source.touch()
    destination = tmp_path / "backup.db"
    destination.write_bytes(b"existing backup")

    result = run_backup(source, destination)

    assert result.returncode == 1
    assert "File exists" in result.stderr
    assert destination.read_bytes() == b"existing backup"


@pytest.mark.parametrize("suffix", ["-journal", "-wal", "-shm"])
def test_does_not_publish_next_to_existing_sidecar(tmp_path: Path, suffix: str) -> None:
    source = tmp_path / "source.db"
    source.touch()
    destination = tmp_path / "backup.db"
    sidecar = tmp_path / f"backup.db{suffix}"
    sidecar.write_bytes(b"leftover sidecar")

    result = run_backup(source, destination)

    assert result.returncode == 1
    assert f"SQLite sidecar already exists: {sidecar}" in result.stderr
    assert not destination.exists()
    assert sidecar.read_bytes() == b"leftover sidecar"
