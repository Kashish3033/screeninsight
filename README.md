# ScreenInsight

A personal screen-activity recorder and workflow analyzer for macOS.

Two background loops run continuously:
- **recorder** — continuous local screen video, in rotating 30-min segments. Never uploaded.
- **sampler** — a screenshot + active app/window title every 60s.

A batch job periodically sends *only* the downscaled screenshots to Claude for
activity classification (category, summary, tags). A report job aggregates
that classified data into a daily/weekly Markdown report with recommendations.

Raw video and screenshots are deleted after 14 days (configurable) once
classified — only the derived text summaries are kept long-term.

## Privacy — read this before running it

This records everything on your screen. Baseline safeguards are built in, but
they're not a substitute for judgment:

- Raw footage/screenshots stay local; only individual downscaled screenshots
  go to the Claude API, only for classification.
- `screeninsight pause` / `screeninsight resume` stop both capture loops
  immediately — use it before banking, entering passwords, or anything else
  you don't want recorded.
- `EXCLUDED_APPS` in `screeninsight/config.py` (or `SCREENINSIGHT_EXCLUDED_APPS`
  env var) auto-pauses capture whenever a listed app is frontmost. Defaults
  include password managers and Terminal — edit this list for your setup.
- Raw video/screenshots are deleted after `RETENTION_DAYS` (default 14).
- There is **no content redaction** in v1 — if a password field or private
  message is on screen and capture isn't paused, it will be recorded/screenshotted.
  Use the pause command / excluded-apps list deliberately.

## Setup

```bash
cd "/Users/kashish/Desktop/Claude Code"
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
brew install ffmpeg   # already done if you followed along
cp .env.example .env  # then fill in ANTHROPIC_API_KEY
screeninsight init
```

### macOS permissions

Grant **Screen Recording** (System Settings → Privacy & Security → Screen
Recording) to whichever process actually opens the capture device:
- For the **recorder**, that's the `ffmpeg` binary itself (not Terminal, not
  Python) — TCC ties the grant to the binary's code signature. If you
  reinstall/upgrade ffmpeg via Homebrew, it may silently lose the grant and
  macOS will prompt again.
- For the **sampler** (screenshots + window titles via `mss`/`CGWindowList`),
  the grant is tied to the Python interpreter (or its parent, e.g. Terminal)
  that runs it.

If a screenshot comes back solid black, or window titles are always empty,
permission wasn't actually granted to that process — check System Settings.

## Running it

Manually, in the foreground (useful for testing):
```bash
screeninsight sampler     # separate terminal
screeninsight recorder    # separate terminal
```

As background services that survive logout/reboot, via launchd:
```bash
cp screeninsight/launchd/*.plist ~/Library/LaunchAgents/
launchctl load -w ~/Library/LaunchAgents/com.screeninsight.recorder.plist
launchctl load -w ~/Library/LaunchAgents/com.screeninsight.sampler.plist
launchctl load -w ~/Library/LaunchAgents/com.screeninsight.classify.plist
launchctl load -w ~/Library/LaunchAgents/com.screeninsight.report.plist
launchctl load -w ~/Library/LaunchAgents/com.screeninsight.retain.plist
```

This installs 5 LaunchAgents:
- `recorder` / `sampler` — start at login, restart if they crash.
- `classify` — runs hourly, classifies any unanalyzed screenshots via Claude Haiku.
- `report` — runs daily at 23:55, writes a Markdown report to `~/ScreenInsight/reports/`.
- `retain` — runs daily at 04:00, deletes raw files past the retention window.

To stop everything:
```bash
launchctl unload ~/Library/LaunchAgents/com.screeninsight.*.plist
```

Logs for each job land in `~/ScreenInsight/logs/`.

## CLI reference

```bash
screeninsight init                        # create DB + data dirs
screeninsight status                      # paused or active?
screeninsight pause / resume              # stop/start both capture loops
screeninsight classify [--batch-size 50]  # classify unanalyzed screenshots now
screeninsight retain [--days 14]          # run retention cleanup now
screeninsight report --period daily|weekly
```

## Data layout

Everything lives under `~/ScreenInsight/` by default (override with
`SCREENINSIGHT_DATA_DIR`):
```
~/ScreenInsight/
  video/            # raw video segments (local only, never uploaded)
  stills/           # raw screenshots (deleted after classification + retention window)
  reports/          # generated Markdown reports
  logs/             # launchd job logs
  screeninsight.db  # SQLite index + classifications
```

## Storage footprint

Video is encoded at 5fps / 1280px-wide / ~800kbps to keep continuous
recording sane — roughly 3.5-4.5GB per 12-hour active day, so with the
default 14-day retention expect a steady-state of ~50-65GB of raw video on
disk (screenshots are small by comparison, a few hundred MB at most).
Tune `SCREENINSIGHT_VIDEO_BITRATE`, `SCREENINSIGHT_VIDEO_FPS`,
`SCREENINSIGHT_VIDEO_SCALE_WIDTH`, or `SCREENINSIGHT_RETENTION_DAYS` in
`.env` if you want a smaller footprint.

## What v1 does not do yet

- No live dashboard or menu bar UI (pause/resume/report are CLI-only).
- No local-only analysis fallback — classification and report generation
  require the Claude API.
- No automatic redaction of sensitive on-screen content.
- No interactive Q&A over historical data yet — reports are static Markdown.
