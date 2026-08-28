"""Batch job: sends unanalyzed screenshots to Claude for activity classification.

Only downscaled screenshots are sent to the API — raw video never leaves the
machine. Run this periodically (e.g. hourly via launchd).
"""

import base64
import json
import re
import time
from io import BytesIO
from pathlib import Path

from anthropic import Anthropic
from PIL import Image

from screeninsight import config
from screeninsight.storage import db

CATEGORIES = ["deep_work", "communication", "meetings", "research", "browsing", "admin", "other"]

SYSTEM_PROMPT = f"""You are classifying a screenshot of someone's computer screen to help them understand their own work patterns. You will be told the frontmost app name and window title as additional context.

Respond with ONLY a JSON object (no markdown fences, no commentary) with these fields:
- "category": one of {CATEGORIES}
- "summary": a short (<15 word) factual description of what's visible (e.g. "Editing Python file in VS Code" or "Reading Slack messages in #eng-team")
- "tags": a list of up to 4 short lowercase keywords

Be factual and specific. Do not speculate about content you can't actually see. Never transcribe or quote sensitive-looking text (passwords, tokens, personal messages) verbatim — describe it generically instead (e.g. "entering credentials", not the credentials themselves)."""

_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def _client() -> Anthropic:
    if not config.ANTHROPIC_API_KEY:
        raise RuntimeError("ANTHROPIC_API_KEY not set. Copy .env.example to .env and fill it in.")
    return Anthropic(api_key=config.ANTHROPIC_API_KEY)


def _downscaled_base64(path: Path) -> str:
    img = Image.open(path)
    img.thumbnail((config.SCREENSHOT_MAX_DIMENSION, config.SCREENSHOT_MAX_DIMENSION))
    buf = BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=80)
    return base64.standard_b64encode(buf.getvalue()).decode("utf-8")


def classify_one(client: Anthropic, capture: dict) -> dict:
    image_b64 = _downscaled_base64(Path(capture["file_path"]))
    context = f"App: {capture.get('app_name') or 'unknown'}\nWindow title: {capture.get('window_title') or 'unknown'}"

    message = client.messages.create(
        model=config.CLASSIFY_MODEL,
        max_tokens=300,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": image_b64}},
                    {"type": "text", "text": context},
                ],
            }
        ],
    )
    text = _FENCE_RE.sub("", message.content[0].text.strip())
    return json.loads(text)


def run(batch_size: int = 50):
    client = _client()
    captures = db.unanalyzed_screenshots(limit=batch_size)
    print(f"[classify] {len(captures)} unanalyzed screenshot(s)")

    for capture in captures:
        try:
            result = classify_one(client, capture)
            db.mark_analyzed(
                capture_id=capture["id"],
                category=result.get("category", "other"),
                summary=result.get("summary", ""),
                tags=",".join(result.get("tags", [])),
                model=config.CLASSIFY_MODEL,
            )
        except Exception as e:
            print(f"[classify] error on capture {capture['id']}: {e}")
        time.sleep(0.2)


if __name__ == "__main__":
    db.init_db()
    run()
