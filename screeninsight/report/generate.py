"""Aggregates classified activity into daily/weekly stats, then asks Claude
to write a narrative report + recommendations. Only aggregate stats (no
images, no raw screen content) are sent to the API for this step.
"""

import json
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone

from anthropic import Anthropic

from screeninsight import config
from screeninsight.storage import db

NARRATIVE_SYSTEM = """You are a thoughtful productivity coach reviewing a summary of someone's actual screen activity over a period of time. You are given aggregated statistics (time per category, time per app, context switches, longest focus streak, busiest hours) — not raw content. Write a concise, honest, specific Markdown report with:
1. A short overview of how their time was actually spent
2. Notable patterns (fragmentation, long focus blocks, time sinks)
3. 3-5 concrete, specific recommendations for improving focus/time management, tailored to what the data shows — not generic productivity advice
Keep it under 500 words. Be direct, not preachy."""


def _parse_ts(ts: str) -> datetime:
    return datetime.fromisoformat(ts)


def aggregate(rows: list[dict]) -> dict:
    interval = config.SCREENSHOT_INTERVAL_SECONDS
    rows = sorted(rows, key=lambda r: r["capture_ts"])

    category_seconds = Counter()
    app_seconds = Counter()
    hour_counts = Counter()

    context_switches = 0
    prev_app = None

    longest_streak_seconds = 0
    current_streak_seconds = 0
    current_streak_category = None

    for row in rows:
        category_seconds[row["category"] or "other"] += interval
        app_seconds[row["app_name"] or "unknown"] += interval
        hour_counts[_parse_ts(row["capture_ts"]).hour] += 1

        if prev_app is not None and row["app_name"] != prev_app:
            context_switches += 1
        prev_app = row["app_name"]

        if row["category"] == current_streak_category:
            current_streak_seconds += interval
        else:
            longest_streak_seconds = max(longest_streak_seconds, current_streak_seconds)
            current_streak_category = row["category"]
            current_streak_seconds = interval
    longest_streak_seconds = max(longest_streak_seconds, current_streak_seconds)

    return {
        "total_captures": len(rows),
        "category_minutes": {k: round(v / 60, 1) for k, v in category_seconds.most_common()},
        "app_minutes": {k: round(v / 60, 1) for k, v in app_seconds.most_common(15)},
        "context_switches": context_switches,
        "longest_focus_streak_minutes": round(longest_streak_seconds / 60, 1),
        "busiest_hours_utc": [h for h, _ in hour_counts.most_common(5)],
    }


def generate_narrative(client: Anthropic, stats: dict, period_label: str) -> str:
    message = client.messages.create(
        model=config.REPORT_MODEL,
        max_tokens=1200,
        system=NARRATIVE_SYSTEM,
        messages=[{"role": "user", "content": f"Period: {period_label}\n\nStats:\n{json.dumps(stats, indent=2)}"}],
    )
    return message.content[0].text


def run(period: str = "daily"):
    db.init_db()
    now = datetime.now(timezone.utc)
    if period == "daily":
        start = now - timedelta(days=1)
    elif period == "weekly":
        start = now - timedelta(days=7)
    else:
        raise ValueError("period must be 'daily' or 'weekly'")

    rows = db.analysis_between(start.isoformat(), now.isoformat())
    if not rows:
        print("[report] no analyzed captures in this period yet")
        return None

    stats = aggregate(rows)

    if not config.ANTHROPIC_API_KEY:
        raise RuntimeError("ANTHROPIC_API_KEY not set. Copy .env.example to .env and fill it in.")
    client = Anthropic(api_key=config.ANTHROPIC_API_KEY)
    narrative = generate_narrative(client, stats, period)

    report_path = config.REPORTS_DIR / f"{period}_{now.strftime('%Y%m%d_%H%M')}.md"
    report_path.write_text(
        f"# ScreenInsight {period.title()} Report\n\n"
        f"{narrative}\n\n---\n\n## Raw stats\n\n```json\n{json.dumps(stats, indent=2)}\n```\n"
    )
    print(f"[report] wrote {report_path}")
    return report_path


if __name__ == "__main__":
    period = sys.argv[1] if len(sys.argv) > 1 else "daily"
    run(period)
