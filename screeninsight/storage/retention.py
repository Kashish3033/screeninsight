"""Deletes raw video/screenshot files past the retention window.

Only removes files whose capture row is either already analyzed (screenshots)
or a video segment (video is never analyzed directly, only screenshots are).
The derived analysis rows (category/summary/tags) are kept indefinitely.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from screeninsight import config
from screeninsight.storage import db


def run(retention_days: int = None):
    retention_days = retention_days if retention_days is not None else config.RETENTION_DAYS
    cutoff = (datetime.now(timezone.utc) - timedelta(days=retention_days)).isoformat()

    stale = db.captures_older_than(cutoff, analyzed_only=True)
    deleted = 0
    for row in stale:
        file_path = Path(row["file_path"])
        if file_path.exists():
            file_path.unlink()
        db.delete_capture_file_record(row["id"])
        deleted += 1

    print(f"[retention] removed {deleted} raw file(s) older than {retention_days} day(s)")
    return deleted


if __name__ == "__main__":
    db.init_db()
    run()
