import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DATA_DIR = Path(os.environ.get("SCREENINSIGHT_DATA_DIR", Path.home() / "ScreenInsight"))
VIDEO_DIR = DATA_DIR / "video"
STILLS_DIR = DATA_DIR / "stills"
REPORTS_DIR = DATA_DIR / "reports"
DB_PATH = DATA_DIR / "screeninsight.db"
PAUSE_FLAG_PATH = DATA_DIR / "PAUSED"
LOG_DIR = DATA_DIR / "logs"

for d in (DATA_DIR, VIDEO_DIR, STILLS_DIR, REPORTS_DIR, LOG_DIR):
    d.mkdir(parents=True, exist_ok=True)

SCREENSHOT_INTERVAL_SECONDS = int(os.environ.get("SCREENINSIGHT_INTERVAL", 60))
VIDEO_SEGMENT_SECONDS = int(os.environ.get("SCREENINSIGHT_SEGMENT_SECONDS", 1800))
RETENTION_DAYS = int(os.environ.get("SCREENINSIGHT_RETENTION_DAYS", 14))

# h264_videotoolbox defaults to quality mode with no bitrate cap, which can hit
# ~2MB/sec (~170GB/day) on a Retina display. These knobs bound continuous
# recording to a sane disk footprint. Defaults: 5fps, 1280px wide, ~800kbps
# -> roughly 4-5GB per 12h active day, ~60-70GB steady-state at 14-day retention.
VIDEO_FPS = int(os.environ.get("SCREENINSIGHT_VIDEO_FPS", 5))
VIDEO_SCALE_WIDTH = int(os.environ.get("SCREENINSIGHT_VIDEO_SCALE_WIDTH", 1280))
VIDEO_BITRATE = os.environ.get("SCREENINSIGHT_VIDEO_BITRATE", "800k")
VIDEO_MAXRATE = os.environ.get("SCREENINSIGHT_VIDEO_MAXRATE", "1000k")

CLASSIFY_MODEL = os.environ.get("SCREENINSIGHT_CLASSIFY_MODEL", "claude-haiku-4-5-20251001")
REPORT_MODEL = os.environ.get("SCREENINSIGHT_REPORT_MODEL", "claude-sonnet-5")

SCREENSHOT_MAX_DIMENSION = 1280

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")

# App names (as reported by NSWorkspace's localizedName) that pause capture entirely
# whenever frontmost. Edit this list for your own sensitive apps.
EXCLUDED_APPS = {
    app.strip()
    for app in os.environ.get(
        "SCREENINSIGHT_EXCLUDED_APPS",
        "1Password,Keychain Access,Bitwarden,Terminal",
    ).split(",")
    if app.strip()
}
