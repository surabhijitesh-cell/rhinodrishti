"""Keep access keys out of error messages, logs and screens."""
import re

_SECRET_PARAM = re.compile(r"(?i)([?&](?:key|api_?key|token|access_token|secret)=)[^&\s'\"]+")
_GOOGLE_KEY = re.compile(r"AIza[0-9A-Za-z_-]{10,}")


def redact_secrets(text) -> str:
    cleaned = _SECRET_PARAM.sub(r"\1[hidden]", str(text or ""))
    return _GOOGLE_KEY.sub("[hidden]", cleaned)


def youtube_auth(key: str) -> dict:
    """Send the key as a header: httpx puts the full URL in every log line and error."""
    return {"X-Goog-Api-Key": key}
