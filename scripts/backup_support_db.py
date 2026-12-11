"""Back up Daily Brew's SQLite database to a new path."""

import argparse
import json
import sqlite3
from pathlib import Path

from daily_brew.support.recovery import RecoveryError, create_backup


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        counts = create_backup(args.source, args.destination)
    except RecoveryError as exc:
        parser.exit(1, f"Backup failed. {exc}\n")
    except (OSError, sqlite3.Error) as exc:
        parser.exit(
            1, f"Backup failed ({type(exc).__name__}). Check paths and storage.\n"
        )
    print(json.dumps({"status": "backed_up", "counts": counts}))


if __name__ == "__main__":
    main()
