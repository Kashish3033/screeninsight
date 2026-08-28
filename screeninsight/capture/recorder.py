"""Continuous local screen video recording via ffmpeg, in rotating segments.

The recorded video never leaves the machine — it is not sent to Claude.
Pauses/resumes the ffmpeg subprocess based on the shared pause flag and
sensitive-app exclusion list, checked once per poll interval.
"""

import shutil
import signal
import subprocess
import sys
import time

from screeninsight import config
from screeninsight.capture import pause
from screeninsight.capture.sampler import get_frontmost_app_name
from screeninsight.storage import db

PAUSE_POLL_SECONDS = 5
INDEX_EVERY_N_POLLS = 12  # ~every 60s at a 5s poll interval

# Python only runs try/finally cleanup on SIGTERM if something turns it into
# an exception -- by default SIGTERM kills the interpreter immediately, which
# would orphan the ffmpeg child (it keeps recording forever). launchd sends
# SIGTERM on `launchctl unload`/stop, so this matters for every real shutdown
# path, not just Ctrl-C.
_proc: subprocess.Popen | None = None


def _handle_terminate(signum, frame):
    _kill_proc()
    sys.exit(0)


signal.signal(signal.SIGTERM, _handle_terminate)
signal.signal(signal.SIGINT, _handle_terminate)


def _kill_proc():
    global _proc
    if _proc is not None and _proc.poll() is None:
        _proc.terminate()
        try:
            _proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            _proc.kill()
            _proc.wait(timeout=5)
    _proc = None


def ffmpeg_path() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise RuntimeError("ffmpeg not found on PATH. Install it with `brew install ffmpeg`.")
    return path


def build_command() -> list[str]:
    output_pattern = str(config.VIDEO_DIR / "%Y%m%d_%H%M%S.mp4")
    return [
        ffmpeg_path(),
        "-f", "avfoundation",
        "-capture_cursor", "1",
        "-r", str(config.VIDEO_FPS),
        "-i", "1:none",
        "-vf", f"scale={config.VIDEO_SCALE_WIDTH}:-2",
        "-c:v", "h264_videotoolbox",
        "-b:v", config.VIDEO_BITRATE,
        "-maxrate", config.VIDEO_MAXRATE,
        "-bufsize", "2000k",
        "-f", "segment",
        "-segment_time", str(config.VIDEO_SEGMENT_SECONDS),
        "-reset_timestamps", "1",
        "-strftime", "1",
        output_pattern,
    ]


def start_process() -> subprocess.Popen:
    return subprocess.Popen(
        build_command(),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def index_finalized_segments():
    """Index completed video segments into the captures table (skips the
    most-recent file, which ffmpeg is still actively writing)."""
    files = sorted(config.VIDEO_DIR.glob("*.mp4"))
    if len(files) < 2:
        return
    existing = db.capture_file_paths("video_segment")
    for f in files[:-1]:
        if str(f) not in existing:
            db.insert_capture(kind="video_segment", app_name=None, window_title=None, file_path=str(f))


def run_forever():
    global _proc
    config.VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    db.init_db()
    poll_count = 0
    print(f"[recorder] recording in {config.VIDEO_SEGMENT_SECONDS}s segments -> {config.VIDEO_DIR}")
    try:
        while True:
            app_name = get_frontmost_app_name()
            want_running = pause.should_capture(app_name)

            if want_running and (_proc is None or _proc.poll() is not None):
                _proc = start_process()
                print("[recorder] started")
            elif not want_running and _proc is not None and _proc.poll() is None:
                _kill_proc()
                print("[recorder] paused")

            poll_count += 1
            if poll_count % INDEX_EVERY_N_POLLS == 0:
                try:
                    index_finalized_segments()
                except Exception as e:
                    print(f"[recorder] index error: {e}")

            time.sleep(PAUSE_POLL_SECONDS)
    finally:
        _kill_proc()


if __name__ == "__main__":
    run_forever()
