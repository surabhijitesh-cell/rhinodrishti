"""Active keyword list, replacement offer and the news filter's use of added words.

Pure tests, no Mongo or network.  Run: cd backend && python -m pytest tests/test_keyword_bank_v55.py -v
"""
import asyncio
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).parent.parent))

import intelligence_filter
import keyword_bank as kb
import rss_fetcher
from routers import keywords_routes as routes


def _doc(name, score=65, **extra):
    return {"keyword": name, "category": "entity", "score": score, "source": "adaptive", **extra}


def test_users_words_always_listed_and_total_capped():
    learned = [_doc(f"learned {i:04}", 100) for i in range(900)]
    active = kb.build_active([_doc("tablighi jamaat", 40, added_at="x")], learned, [], set())
    assert len(active) == kb.MAX_KEYWORDS
    assert active[0]["keyword"] == "tablighi jamaat" and active[0]["mine"]


def test_retired_words_left_out_and_copies_merged():
    active = kb.build_active([_doc("Bangladesh Air Force", added_at="x")],
                             [_doc("bangladesh air force", 90), _doc("Church", 100)],
                             [{"keyword": "Dhaka", "type": "geo", "score": 80, "source": "seed"}], {"church"})
    assert [k["keyword"] for k in active] == ["Bangladesh Air Force", "Dhaka"]


def test_uses_counted_once_per_story_on_whole_words():
    texts = ["Bangladesh Air Force jets; Bangladesh Air Force denies.", "The placement", "PLA, BANGLADESH!",
             "বাংলাদেশ বিমান বাহিনী।"]
    uses = kb.count_uses(["Bangladesh Air Force", "PLA", "Bangladesh", "বিমান বাহিনী", "never"], texts)
    assert uses == {"Bangladesh Air Force": 1, "PLA": 1, "Bangladesh": 2, "বিমান বাহিনী": 1, "never": 0}


def test_weakest_is_least_used_then_lowest_score_and_spares_users_words():
    active = [kb.to_entry(d) for d in (_doc("mine", 1, added_at="x"), _doc("busy", 10), _doc("idle high", 90), _doc("idle low", 40))]
    names = [k["keyword"] for k in kb.weakest(active, {"busy": 7})]
    assert names == ["idle low", "idle high", "busy"]


def test_added_word_passes_the_news_filters(monkeypatch):
    story = {"title": "Dhaka orders the J-10CE", "raw_content": "", "region": "International", "category": "international"}
    story["title"] = "Air show features the J-10CE"
    monkeypatch.setattr(intelligence_filter, "USER_KEYWORDS", ())
    assert not intelligence_filter.hard_filter(story)[0]
    monkeypatch.setattr(intelligence_filter, "USER_KEYWORDS", ("j-10ce",))
    assert intelligence_filter.hard_filter(story) == (True, "user_keyword:j-10ce")
    assert rss_fetcher.is_ner_relevant(story)
    sport = {**story, "title": "IPL cricket match, J-10CE flypast"}
    assert not intelligence_filter.hard_filter(sport)[0]


class _Store:
    """Just enough of the collection for the add endpoint."""
    def __init__(self, docs):
        self.docs = docs

    def _hits(self, q):
        cond = q["keyword"]
        if isinstance(cond, dict):
            return [d for d in self.docs if re.search(cond["$regex"], d["keyword"], re.I)]
        return [d for d in self.docs if d["keyword"] == cond]

    async def find_one(self, q, _):
        return next(iter(self._hits(q)), None)

    async def update_many(self, q, change):
        hits = self._hits(q)
        for d in hits:
            d.update(change["$set"])
            for key in change.get("$unset", {}):
                d.pop(key, None)
        return SimpleNamespace(matched_count=len(hits))

    async def insert_one(self, doc):
        self.docs.append(doc)


@pytest.fixture
def full_store(monkeypatch):
    store = _Store([_doc("alpha", 90), _doc("beta", 80), _doc("Bangladesh Air Force", 65)])

    async def active(_):
        live = [d for d in store.docs if not d.get("retired")]
        return kb.build_active([d for d in live if d.get("added_at")], [d for d in live if not d.get("added_at")],
                               [], {d["keyword"].lower() for d in store.docs if d.get("retired")})

    async def nothing(_):
        return None

    monkeypatch.setattr(kb, "MAX_KEYWORDS", 2)
    monkeypatch.setattr(routes, "MAX_KEYWORDS", 2)
    monkeypatch.setattr(kb, "active_keywords", active)
    monkeypatch.setattr(kb, "refresh_user_keywords", nothing)
    monkeypatch.setattr(routes, "db", type("Db", (), {"keyword_store": store}))
    return store, active


def _add(**body):
    return asyncio.run(routes.add_keyword_manually(body))


def test_full_list_asks_for_a_replacement_then_swaps(full_store):
    store, active = full_store
    with pytest.raises(HTTPException) as err:
        _add(keyword="bangladesh air force")
    assert err.value.detail["reason"] == "full"
    assert not any(d.get("added_at") for d in store.docs)
    assert "in place of 'beta'" in _add(keyword="bangladesh air force", replace="beta")["message"]
    assert [k["keyword"] for k in asyncio.run(active(None))] == ["Bangladesh Air Force", "alpha"]
    with pytest.raises(HTTPException) as err:
        _add(keyword="Bangladesh Air Force")
    assert err.value.detail["reason"] == "exists"


def test_word_already_in_use_needs_no_swap_and_swapped_word_can_return(full_store):
    store, active = full_store
    _add(keyword="beta")
    _add(keyword="new word", replace="alpha")
    assert {k["keyword"] for k in asyncio.run(active(None))} == {"beta", "new word"}
    _add(keyword="alpha", replace="new word")
    assert {k["keyword"] for k in asyncio.run(active(None))} == {"beta", "alpha"}


def test_any_word_can_be_removed_and_added_back(full_store):
    store, active = full_store
    _add(keyword="alpha")
    asyncio.run(routes.remove_keyword({"keyword": "ALPHA"}))
    assert [k["keyword"] for k in asyncio.run(active(None))] == ["beta", "Bangladesh Air Force"]
    assert any(d["keyword"] == "alpha" for d in store.docs)
    with pytest.raises(HTTPException) as err:
        asyncio.run(routes.remove_keyword({"keyword": "alpha"}))
    assert err.value.status_code == 404
    _add(keyword="alpha", replace="beta")
    assert {k["keyword"] for k in asyncio.run(active(None))} == {"alpha", "Bangladesh Air Force"}


def test_removing_a_built_in_word_that_was_never_stored_sticks():
    store = _Store([])
    db = SimpleNamespace(keyword_store=store)
    asyncio.run(kb.retire(db, {"keyword": "ambush", "type": "primary", "score": 70, "source": "seed"}))
    assert store.docs[0]["retired"] and store.docs[0]["category"] == "primary"
