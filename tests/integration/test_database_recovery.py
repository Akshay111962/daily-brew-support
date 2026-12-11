import errno
import hashlib
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest

from daily_brew.support import recovery
from daily_brew.support.import_data import import_support_csv
from daily_brew.support.recovery import (
    RecoveryError,
    create_backup,
    manifest_path,
    restore_backup,
    verify_backup,
)
from daily_brew.support.repository import SupportRepository
from daily_brew.support.service import SupportService

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def source(tmp_path):
    db = tmp_path / "active.sqlite3"
    import_support_csv(db, ROOT / "data/orders.csv", ROOT / "data/tickets.csv")
    return db


def test_wal_backup_and_restore_during_write(source, tmp_path, monkeypatch):
    service = SupportService(SupportRepository(source))
    _, tickets = service.list_open_tickets(limit=2)
    ticket = tickets[0].ticket
    order = service.search_orders(ticket.customer_phone).orders[0]
    service.save_reply_draft(ticket.ticket_id, "Synthetic draft before snapshot")
    snapshot, restored = tmp_path / "backup.sqlite3", tmp_path / "restored.sqlite3"
    original_counts = recovery._counts
    persisted = False

    with ThreadPoolExecutor(max_workers=1) as writer:

        def concurrent_counts(connection):
            nonlocal persisted
            counts = original_counts(connection)
            if not persisted:
                persisted = True
                writer.submit(
                    service.save_reply_draft,
                    ticket.ticket_id,
                    "Concurrent draft update",
                ).result(timeout=10)
                writer.submit(
                    service.save_reply_draft,
                    tickets[1].ticket.ticket_id,
                    "Concurrent new draft",
                ).result(timeout=10)
            return counts

        monkeypatch.setattr(recovery, "_counts", concurrent_counts)
        with closing(sqlite3.connect(source)) as active:
            assert active.execute("PRAGMA journal_mode").fetchone() == ("wal",)
            counts = create_backup(source, snapshot)

    assert persisted
    assert counts == {"orders": 1000, "tickets": 120, "reply_drafts": 1}
    assert verify_backup(snapshot) == restore_backup(snapshot, restored) == counts
    assert not snapshot.with_name(snapshot.name + "-wal").exists()
    restored_service = SupportService(SupportRepository(restored))
    assert restored_service.search_orders(order.order_id).orders == (
        service.search_orders(order.order_id).orders
    )
    _, views = restored_service.list_open_tickets(limit=200)
    saved = next(
        view.saved_draft for view in views if view.ticket.ticket_id == ticket.ticket_id
    )
    assert saved.draft_text == "Synthetic draft before snapshot"
    _, live = service.list_open_tickets(limit=1)
    assert live[0].saved_draft.draft_text == "Concurrent draft update"
    with closing(sqlite3.connect(source)) as active:
        assert original_counts(active)["reply_drafts"] == 2


def test_manifest_counts_and_digest_detect_tampering(source, tmp_path):
    backup = tmp_path / "backup.sqlite3"
    create_backup(source, backup)
    manifest = manifest_path(backup)
    metadata = json.loads(manifest.read_text(encoding="utf-8"))
    metadata["counts"]["orders"] += 1
    manifest.write_text(json.dumps(metadata), encoding="utf-8")
    with pytest.raises(RecoveryError, match="row counts"):
        restore_backup(backup, tmp_path / "restored.sqlite3")
    assert not (tmp_path / "restored.sqlite3").exists()
    with backup.open("r+b") as handle:
        handle.write(b"invalid")
    with pytest.raises(RecoveryError, match="SHA-256"):
        verify_backup(backup)
    metadata["sha256"] = hashlib.sha256(backup.read_bytes()).hexdigest()
    manifest.write_text(json.dumps(metadata), encoding="utf-8")
    with pytest.raises(sqlite3.DatabaseError):
        verify_backup(backup)


def test_existing_destinations_are_never_overwritten(source, tmp_path):
    backup = tmp_path / "backup.sqlite3"
    create_backup(source, backup)
    original = backup.read_bytes()
    with pytest.raises(RecoveryError, match="already exists"):
        create_backup(source, backup)
    with pytest.raises(RecoveryError, match="already exists"):
        restore_backup(backup, source)
    missing = tmp_path / "new.sqlite3"
    sidecar = missing.with_name(missing.name + "-wal")
    sidecar.write_bytes(b"preserve")
    with pytest.raises(RecoveryError, match="sidecar"):
        restore_backup(backup, missing)
    assert sidecar.read_bytes() == b"preserve"
    assert backup.read_bytes() == original


def test_invalid_schema_and_foreign_keys_fail_before_publication(source, tmp_path):
    missing = tmp_path / "missing.sqlite3"
    backup = tmp_path / "backup.sqlite3"
    with pytest.raises(sqlite3.OperationalError):
        create_backup(missing, backup)
    assert not missing.exists()
    with closing(sqlite3.connect(source)) as writer, writer:
        writer.execute(
            "INSERT INTO reply_drafts VALUES (?, ?, ?, ?)",
            ("missing", "fixture", "fixture", "fixture"),
        )
    with pytest.raises(RecoveryError, match="foreign key check"):
        create_backup(source, backup)
    assert not backup.exists()
    with closing(sqlite3.connect(source)) as writer, writer:
        writer.execute("DROP TABLE reply_drafts")
    with pytest.raises(RecoveryError, match="support tables"):
        create_backup(source, backup)
    assert not manifest_path(backup).exists()


def test_publish_failure_cleans_partial_pair(source, tmp_path, monkeypatch):
    destination = tmp_path / "backup.sqlite3"
    publish = recovery._publish

    def fail_database_publish(src, dst):
        if dst == destination:
            raise OSError(errno.ENOSPC, "Synthetic storage exhaustion")
        return publish(src, dst)

    monkeypatch.setattr(recovery, "_publish", fail_database_publish)
    with pytest.raises(OSError) as failure:
        create_backup(source, destination)
    assert failure.value.errno == errno.ENOSPC
    assert not destination.exists() and not manifest_path(destination).exists()
    assert not list(tmp_path.glob(".daily-brew-*"))
    assert source.exists()
