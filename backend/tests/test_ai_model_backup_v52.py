"""v52 - the app survives its AI model being withdrawn, and tells the admins when
grading stops. No network, DB or LLM."""
import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ai_health  # noqa: E402
import llm_client  # noqa: E402
import shared  # noqa: E402
import utils.notifications as notifications  # noqa: E402
from llm_client import BACKUP_MODEL, MODEL, THINKING_HEADROOM_TOKENS  # noqa: E402


class ApiError(Exception):
    def __init__(self, status_code, text):
        super().__init__(text)
        self.status_code = status_code


def _client(monkeypatch, error=None):
    sent = []

    async def create(**kwargs):
        sent.append(kwargs)
        if error and kwargs["model"] == MODEL:
            raise error
        return SimpleNamespace(usage=None, choices=[])

    monkeypatch.setattr(llm_client, "_backup_used_at", 0.0)
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    return llm_client._with_usage_tracking(client), sent


def test_short_answers_get_room_for_the_models_thinking(monkeypatch):
    client, sent = _client(monkeypatch)
    asyncio.run(client.chat.completions.create(model=MODEL, max_tokens=120, messages=[]))
    assert sent[0]["max_tokens"] == 120 + THINKING_HEADROOM_TOKENS
    assert sent[0]["extra_body"]["reasoning"]["effort"] == "minimal"


def test_other_models_are_sent_unchanged(monkeypatch):
    client, sent = _client(monkeypatch)
    asyncio.run(client.chat.completions.create(model="other", max_tokens=80, messages=[]))
    assert sent[0]["max_tokens"] == 80 and "reasoning" not in sent[0]["extra_body"]


@pytest.mark.parametrize("error", [
    ApiError(404, "No endpoints found for google/gemini-3.6-flash."),
    ApiError(400, "google/gemini-3.6-flash is not a valid model ID"),
])
def test_withdrawn_model_switches_to_the_backup(monkeypatch, error):
    client, sent = _client(monkeypatch, error)
    asyncio.run(client.chat.completions.create(model=MODEL, max_tokens=120, messages=[]))
    assert [c["model"] for c in sent] == [MODEL, BACKUP_MODEL]
    assert sent[1]["max_tokens"] == 120 + THINKING_HEADROOM_TOKENS  # room added once, not twice
    assert llm_client.backup_model_used_within(60)


@pytest.mark.parametrize("error", [ApiError(402, "Insufficient credits"), ApiError(429, "rate limit"), ApiError(400, "bad request")])
def test_other_errors_do_not_switch_model(monkeypatch, error):
    client, sent = _client(monkeypatch, error)
    with pytest.raises(ApiError):
        asyncio.run(client.chat.completions.create(model=MODEL, messages=[]))
    assert len(sent) == 1 and not llm_client.backup_model_used_within(60)


def test_health_problem():
    assert ai_health.health_problem(0, 30, "x", False)[0] == "ai_grading_stopped"
    assert ai_health.health_problem(20, 10, "x", False) is None
    assert ai_health.health_problem(0, 1, "x", False) is None
    assert ai_health.health_problem(20, 0, "", True)[0] == "ai_backup_model"


@pytest.mark.parametrize("already_told, expected", [(None, 1), ({"id": "n"}, 0)])
def test_admins_are_told_once(monkeypatch, already_told, expected):
    sent = []

    async def find_one(query):
        return already_told

    async def to_list(_):
        return [{"id": "admin1"}]

    async def dispatch(**kwargs):
        sent.append(kwargs)

    monkeypatch.setattr(llm_client, "_backup_used_at", 0.0)
    monkeypatch.setattr(shared, "db", SimpleNamespace(
        notifications=SimpleNamespace(find_one=find_one),
        users=SimpleNamespace(find=lambda *a: SimpleNamespace(to_list=to_list))))
    monkeypatch.setattr(notifications, "create_and_dispatch_notification", dispatch)
    asyncio.run(ai_health.alert_if_unhealthy(0, 30, "NotFoundError"))
    assert len(sent) == expected
    if sent:
        assert sent[0]["recipient_user_ids"] == ["admin1"]
