# Daily Brew SQLite backup and recovery

The support database uses WAL on local storage. Back up the live file with SQLite's Online Backup API. Copying only the database file can omit committed transactions in the WAL. The tool reads table counts and the database within one pinned SQLite read transaction. The resulting snapshot is standalone and can be verified independently. [SQLite backup API](https://www.sqlite.org/backup.html) · [WAL](https://www.sqlite.org/wal.html)

## Create and validate

From the repository root with the locked Python environment active, create a private backup directory, then run:

```powershell
$env:PYTHONPATH = "src"
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
python scripts/backup_support_db.py data/support.sqlite3 "backups/support-$stamp.sqlite3"
python scripts/verify_support_db_backup.py "backups/support-$stamp.sqlite3"
```

Supply the explicit database path from `DAILY_BREW_SUPPORT_DB_PATH`. Keep the snapshot and its adjacent `.support-backup.json` manifest together. The manifest contains SHA-256, UTC time, and counts for orders, tickets and reply drafts. Validation checks the digest, table columns and foreign keys, `integrity_check`, `foreign_key_check`, and row counts. Output contains status and counts only. Use a filesystem supporting local atomic rename on Windows or hard links on POSIX. An interrupted publication can leave a lone manifest. Keep that artifact for investigation and use a new timestamp for the next attempt.

Use a restricted parent directory. On POSIX the tools create files with mode 0600 inside a private temporary directory. On Windows configure the parent directory's NTFS ACL for the backup operator and service account. Encrypt live and backup volumes at rest. Send encrypted backup pairs to separate, access-controlled storage and periodically verify the copy there. The hash checks accidental alteration. Authentication of off-host artifacts depends on the storage and access controls.

## Restore to an isolated path

```powershell
python scripts/verify_support_db_backup.py "backups/support-$stamp.sqlite3" --restore-to "backups/recovered-$stamp.sqlite3"
```

Use a path with no existing database or journal sidecars. The command validates the pair, creates and verifies a new SQLite copy, then publishes it exclusively. Verify counts and representative searches by phone, order ID and AWB in the recovered repository. Open a known archived ticket and confirm its saved draft is present and unsent. Keep the original database and its WAL/SHM files together. For a production cutover, stop writes, take a final snapshot if possible, configure the application to use the new verified path, and run readiness and staff smoke tests before switching traffic.

## Backup schedule and limits

Start with nightly encrypted backups, an additional backup before data imports or releases, and a monthly restore rehearsal. A candidate retention policy is 14 daily and 8 weekly backup pairs, subject to the organization’s data obligations. Nightly backups imply a **target RPO of 24 hours** if scheduled jobs and off-host uploads succeed. Use a **planning RTO of one hour** and revise it after timing an off-host retrieval, validation, and production-sized restore. These are operational targets. This rehearsal used 1,000 synthetic orders and 120 tickets and did not time production disaster recovery.

A backup pins WAL pages during the source read transaction and can delay checkpoints. Monitor WAL growth and available storage. The SQLite copy has a 120-second deadline and counts can take longer on large databases. Stop and investigate failed backups before pruning older pairs. The restore drill verified a concurrent writer, counts and draft contents on a new file. Physical disk failure, cutover of real data, off-host retention, and production restore duration remain unverified.
