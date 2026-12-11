"""Verify a Daily Brew SQLite backup or restore it to a new path."""

import argparse
import json
import sqlite3
from pathlib import Path

from daily_brew.support.recovery import RecoveryError, restore_backup, verify_backup


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup", type=Path)
    parser.add_argument("--restore-to", type=Path)
    args = parser.parse_args()
    try:
        if args.restore_to is None:
            counts = verify_backup(args.backup)
        else:
            counts = restore_backup(args.backup, args.restore_to)
    except RecoveryError as exc:
        parser.exit(1, f"Recovery check failed. {exc}\n")
    except (OSError, ValueError, sqlite3.Error) as exc:
        parser.exit(1, f"Recovery check failed ({type(exc).__name__}).\n")
    print(
        json.dumps(
            {
                "status": "verified" if args.restore_to is None else "restored",
                "counts": counts,
            }
        )
    )


if __name__ == "__main__":
    main()
