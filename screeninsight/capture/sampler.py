"""Periodic screenshot + active app/window metadata capture loop.

Runs every SCREENSHOT_INTERVAL_SECONDS. Skips capture while paused or while
an excluded (sensitive) app is frontmost. Writes screenshots to disk and
indexes them in SQLite for later classification.
"""

import time
from datetime import datetime

import mss
import mss.tools
from AppKit import NSWorkspace
from Quartz import (
    CGWindowListCopyWindowInfo,
    kCGWindowListOptionOnScreenOnly,
    kCGNullWindowID,
    kCGWindowLayer,
    kCGWindowOwnerName,
    kCGWindowName,
)

from screeninsight import config
from screeninsight.capture import pause
from screeninsight.storage import db


def get_frontmost_app_name() -> str | None:
    app = NSWorkspace.sharedWorkspace().frontmostApplication()
    if app is None:
        return None
    return app.localizedName()


def get_frontmost_window_title(app_name: str | None) -> str | None:
    """Best-effort window title lookup via CGWindowList (requires Screen Recording
    permission). Falls back to None if unavailable or empty."""
    info_list = CGWindowListCopyWindowInfo(kCGWindowListOptionOnScreenOnly, kCGNullWindowID)
    if not info_list:
        return None
    for window in info_list:
        if window.get(kCGWindowLayer) != 0:
            continue
        owner = window.get(kCGWindowOwnerName)
        if app_name and owner != app_name:
            continue
        title = window.get(kCGWindowName)
        if title:
            return title
    return None


def take_screenshot(path):
    with mss.mss() as sct:
        monitor = sct.monitors[1]  # primary display; monitors[0] is the "all monitors" virtual bbox
        shot = sct.grab(monitor)
        mss.tools.to_png(shot.rgb, shot.size, output=str(path))


def capture_once():
    app_name = get_frontmost_app_name()

    if not pause.should_capture(app_name):
        return

    window_title = get_frontmost_window_title(app_name)

    ts = datetime.now()
    filename = ts.strftime("%Y%m%d_%H%M%S_%f") + ".png"
    path = config.STILLS_DIR / filename

    take_screenshot(path)
    db.insert_capture(kind="screenshot", app_name=app_name, window_title=window_title, file_path=str(path))


def run_forever():
    db.init_db()
    print(f"[sampler] capturing every {config.SCREENSHOT_INTERVAL_SECONDS}s -> {config.STILLS_DIR}")
    while True:
        try:
            capture_once()
        except Exception as e:
            print(f"[sampler] error: {e}")
        time.sleep(config.SCREENSHOT_INTERVAL_SECONDS)


if __name__ == "__main__":
    run_forever()
