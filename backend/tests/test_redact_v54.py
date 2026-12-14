"""Access keys must never reach an error message, a log line or the Source health panel.

Run:  cd backend && python -m pytest tests/test_redact_v54.py -v
"""
import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

import youtube_fetcher
from source_health import record_error
from utils.redact import redact_secrets

FAKE_KEY = "AIza" + "x" * 35


def test_key_removed_but_reason_kept():
    msg = f"Client error '429 Too Many Requests' for url 'https://x.test/search?part=a&key={FAKE_KEY}&channelId=UC1'"
    out = redact_secrets(msg)
    assert FAKE_KEY not in out
    assert "429 Too Many Requests" in out and "channelId=UC1" in out


def test_shortened_key_and_tokens_removed():
    assert "AIza" not in redact_secrets("boom " + FAKE_KEY[:20])
    assert "abc123" not in redact_secrets("https://x.test/?token=abc123")
    assert redact_secrets(None) == ""
    assert redact_secrets("no content") == "no content"


def test_stored_error_has_no_key():
    saved = {}

    async def update_one(query, change, upsert):
        saved.update(change["$set"])

    db = SimpleNamespace(source_health=SimpleNamespace(update_one=update_one))
    asyncio.run(record_error(db, "youtube", "DD News", f"https://x.test/?key={FAKE_KEY}"))
    assert FAKE_KEY not in saved["last_error"]


def test_youtube_request_keeps_key_out_of_address(monkeypatch):
    seen = []

    def reply(request):
        seen.append(request)
        return httpx.Response(429, request=request)

    real_client = httpx.Client
    monkeypatch.setenv("YOUTUBE_API_KEY", FAKE_KEY)
    monkeypatch.setattr(youtube_fetcher.httpx, "Client",
                        lambda **kw: real_client(transport=httpx.MockTransport(reply), **kw))
    with pytest.raises(httpx.HTTPStatusError) as err:
        youtube_fetcher._search_youtube(channel_id="UC1", raise_errors=True)
    assert FAKE_KEY not in str(seen[0].url) and FAKE_KEY not in str(err.value)
    assert seen[0].headers["X-Goog-Api-Key"] == FAKE_KEY
