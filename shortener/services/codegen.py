import re
import secrets
import string
import uuid

from shortener.models import LinkTemplate

_URL_SAFE_CHARS = string.ascii_letters + string.digits + "-_"


def _render_pattern(pattern: str, payload: dict) -> str:
    def replace_uuid(_match: re.Match) -> str:
        return uuid.uuid4().hex

    def replace_rand(match: re.Match) -> str:
        length = int(match.group(1))
        return "".join(secrets.choice(_URL_SAFE_CHARS) for _ in range(length))

    def replace_key(match: re.Match) -> str:
        key = match.group(1)
        value = payload.get(key, "")
        return str(value) if value is not None else ""

    rendered = re.sub(r"\{uuid\}", replace_uuid, pattern)
    rendered = re.sub(r"\{rand:(\d+)\}", replace_rand, rendered)
    rendered = re.sub(r"\{([A-Za-z0-9_]+)\}", replace_key, rendered)
    return rendered


def _normalize_code(value: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9_-]+", "-", value)
    normalized = re.sub(r"-{2,}", "-", normalized).strip("-")
    return normalized


def generate_code(template: LinkTemplate | None, payload: dict) -> str:
    pattern = template.pattern if template else "{rand:8}"
    rendered = _render_pattern(pattern, payload)
    normalized = _normalize_code(rendered)
    if not normalized:
        normalized = uuid.uuid4().hex[:8]
    return normalized
