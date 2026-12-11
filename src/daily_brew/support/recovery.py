"""Create and verify standalone SQLite snapshots without overwriting files."""

import hashlib
import json
import os
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from daily_brew.support.repository import SCHEMA_SQL

_TABLES = ("orders", "tickets", "reply_drafts")
_SIDECARS = ("-wal", "-shm", "-journal")
_MANIFEST_SUFFIX = ".support-backup.json"


class RecoveryError(Exception):
    """An operator-facing error without record contents."""


def manifest_path(database: Path) -> Path:
    return database.with_name(database.name + _MANIFEST_SUFFIX)


def _connect_existing(path: Path, *, immutable: bool = False) -> sqlite3.Connection:
    uri = path.resolve().as_uri() + "?mode=ro"
    if immutable:
        uri += "&immutable=1"
    connection = sqlite3.connect(uri, uri=True, timeout=5)
    connection.execute("PRAGMA query_only = ON")
    return connection


def _schema(connection: sqlite3.Connection) -> dict:
    tables = connection.execute(
        "SELECT name FROM sqlite_schema WHERE type IN ('table', 'view', 'trigger') "
        "AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    if sorted(name for (name,) in tables) != sorted(_TABLES):
        raise RecoveryError(
            "Database does not contain the expected support tables only"
        )
    return {
        table: (
            connection.execute(f"PRAGMA table_xinfo({table})").fetchall(),
            connection.execute(f"PRAGMA foreign_key_list({table})").fetchall(),
        )
        for table in _TABLES
    }


def _check_schema(connection: sqlite3.Connection) -> None:
    with closing(sqlite3.connect(":memory:")) as expected:
        expected.executescript(SCHEMA_SQL)
        if _schema(connection) != _schema(expected):
            raise RecoveryError(
                "Database schema differs from the support repository schema"
            )


def _counts(connection: sqlite3.Connection) -> dict[str, int]:
    return {
        table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in _TABLES
    }


def _validate(connection: sqlite3.Connection) -> dict[str, int]:
    if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise RecoveryError("Database integrity check failed")
    _check_schema(connection)
    if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise RecoveryError("Database foreign key check failed")
    return _counts(connection)


def _sidecars(path: Path) -> tuple[Path, ...]:
    return tuple(path.with_name(path.name + suffix) for suffix in _SIDECARS)


def _require_new(path: Path) -> None:
    for candidate in (path, *_sidecars(path)):
        if os.path.lexists(candidate):
            raise RecoveryError("Destination or SQLite sidecar already exists")


def _snapshot(source: sqlite3.Connection, target: Path) -> dict[str, int]:
    # Pin the counts and Online Backup API to the same read snapshot. WAL writers
    # can commit during the backup without changing what this connection sees.
    source.execute("BEGIN")
    _check_schema(source)
    expected = _counts(source)
    deadline = monotonic() + 120

    def progress(status: int, remaining: int, total: int) -> None:
        if monotonic() >= deadline:
            raise RecoveryError("Online backup exceeded its 120-second deadline")

    target.touch(mode=0o600, exist_ok=False)
    with closing(sqlite3.connect(target, timeout=5)) as output:
        source.backup(output, pages=128, progress=progress, sleep=0.05)
        if output.execute("PRAGMA journal_mode = DELETE").fetchone() != ("delete",):
            raise RecoveryError("Could not finalize a standalone SQLite snapshot")
        counts = _validate(output)
        if counts != expected:
            raise RecoveryError(
                "Snapshot table counts differ from the source transaction"
            )
    _sync_file(target)
    return counts


def _sync_file(path: Path) -> None:
    with path.open("r+b") as handle:
        os.fsync(handle.fileno())


def _digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _publish(source: Path, destination: Path) -> None:
    # Windows rename refuses an existing destination. POSIX rename can replace it,
    # so use an exclusive hard link there. The private staging directory is local.
    if os.name == "nt":
        os.rename(source, destination)
    else:
        os.link(source, destination)


def create_backup(source: Path, destination: Path) -> dict[str, int]:
    manifest = manifest_path(destination)
    _require_new(destination)
    if os.path.lexists(manifest):
        raise RecoveryError("Backup manifest already exists")
    with TemporaryDirectory(prefix=".daily-brew-", dir=destination.parent) as directory:
        temporary = Path(directory) / "snapshot.sqlite3"
        statement = Path(directory) / "manifest.json"
        with closing(_connect_existing(source)) as connection:
            counts = _snapshot(connection, temporary)
        metadata = {
            "format": 1,
            "created_at": datetime.now(UTC).isoformat(),
            "sha256": _digest(temporary),
            "counts": counts,
        }
        statement.touch(mode=0o600, exist_ok=False)
        statement.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        _sync_file(statement)

        # Publish the database last so readers never see it without its manifest.
        _publish(statement, manifest)
        try:
            _publish(temporary, destination)
        except OSError:
            manifest.unlink()
            raise
    return counts


def verify_backup(database: Path) -> dict[str, int]:
    if any(os.path.lexists(path) for path in _sidecars(database)):
        raise RecoveryError("Backup must be standalone and have no SQLite sidecars")
    with manifest_path(database).open(encoding="utf-8") as handle:
        metadata = json.load(handle)
    if not isinstance(metadata, dict) or metadata.get("format") != 1:
        raise RecoveryError("Backup manifest format is unsupported")
    if metadata.get("sha256") != _digest(database):
        raise RecoveryError("Backup SHA-256 does not match its manifest")
    with closing(_connect_existing(database, immutable=True)) as connection:
        counts = _validate(connection)
    if metadata.get("counts") != counts:
        raise RecoveryError("Backup row counts do not match its manifest")
    return counts


def restore_backup(backup: Path, destination: Path) -> dict[str, int]:
    _require_new(destination)
    counts = verify_backup(backup)
    with TemporaryDirectory(prefix=".daily-brew-", dir=destination.parent) as directory:
        temporary = Path(directory) / "restored.sqlite3"
        with closing(_connect_existing(backup, immutable=True)) as source:
            if _snapshot(source, temporary) != counts:
                raise RecoveryError(
                    "Restored row counts differ from the verified backup"
                )
        # Recheck the source pair after copying, before publishing the restored file.
        verify_backup(backup)
        _publish(temporary, destination)
    return counts
