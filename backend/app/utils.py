from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any


def utcnow() -> datetime:
    """Return a naive UTC datetime suitable for SQLite storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso_utc(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value.replace(microsecond=0).isoformat() + "Z"


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def parse_count(value: Any) -> int:
    if value is None:
        return 0
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(round(value))
    text = str(value).strip().replace(",", "").replace("，", "").replace(" ", "")
    if not text or text in {"-", "--"}:
        return 0
    unit = 1.0
    if text.endswith("亿"):
        unit = 100_000_000.0
        text = text[:-1]
    elif text.lower().endswith("w") or text.endswith("万"):
        unit = 10_000.0
        text = text[:-1]
    text = text.rstrip("+")
    # Handles strings such as "约1.2万" or "粉丝数: 2,263".
    number = ""
    for idx, char in enumerate(text):
        if char.isdigit() or (char == "." and number and "." not in number):
            number += char
        elif number and char in {" ", "人", "次", "元"}:
            continue
        elif number:
            break
    if not number:
        return 0
    try:
        return int(round(float(number) * unit))
    except ValueError:
        return 0


def safe_filename(value: str, fallback: str = "item") -> str:
    cleaned = "".join(ch for ch in value if ch.isalnum() or ch in {"-", "_", "."})
    cleaned = cleaned.strip("._")
    return cleaned[:80] or fallback


def redact(value: Any, depth: int = 0) -> Any:
    """Remove common secret keys before a value is put into logs."""
    if depth > 5:
        return "[truncated]"
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for key, item in value.items():
            lowered = str(key).lower()
            if any(word in lowered for word in ("password", "passwd", "token", "cookie", "authorization", "secret", "credential")):
                result[str(key)] = "[redacted]"
            else:
                result[str(key)] = redact(item, depth + 1)
        return result
    if isinstance(value, list):
        return [redact(item, depth + 1) for item in value[:50]]
    if isinstance(value, str) and len(value) > 2000:
        return value[:2000] + "…"
    return value
