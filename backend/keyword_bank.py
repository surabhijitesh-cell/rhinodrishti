"""The active keyword list: at most MAX_KEYWORDS, the user's own words first.

keyword_store holds every word the app has ever learned (10,000+). `added_at` marks a
word a person added; `retired` marks one removed or swapped out of the list. Nothing is deleted.
"""
import asyncio
import re
import time
from collections import Counter
from datetime import datetime, timedelta, timezone

import intelligence_filter
from keyword_engine import MAX_KEYWORDS

USER_ADDED = {"added_at": {"$exists": True}, "retired": {"$ne": True}}
USE_WINDOW_DAYS = 30
TEXTS_CACHE_S = 6 * 3600
KEPT_SEVERITIES = ["critical", "high", "medium", "low"]
_SPLIT = re.compile(r"[\s.,;:!?'\"()\[\]{}|/“”‘’।]+")
_texts_cache = {"at": 0.0, "texts": []}


def to_entry(doc: dict) -> dict:
    return {
        "keyword": doc.get("keyword", ""),
        "type": doc.get("category") or doc.get("type") or "primary",
        "score": doc.get("score", 50),
        "source": "manual" if doc.get("added_at") else doc.get("source", "stored"),
        "mine": bool(doc.get("added_at")),
    }


def build_active(mine: list, stored: list, generated: list, retired: set) -> list:
    """The user's words always, then the best-scored others until the list is full."""
    own = {d["keyword"].lower(): to_entry(d) for d in mine}
    rest = {}
    for doc in [*generated, *stored]:
        key = (doc.get("keyword") or "").lower()
        if not key or key in own or key in retired:
            continue
        if key not in rest or doc.get("score", 0) > rest[key]["score"]:
            rest[key] = to_entry(doc)
    by_score = lambda k: (-k["score"], k["keyword"].lower())
    room = max(0, MAX_KEYWORDS - len(own))
    return sorted(own.values(), key=by_score) + sorted(rest.values(), key=by_score)[:room]


async def active_keywords(db) -> list:
    from keyword_engine import generate_keywords
    no_id = {"_id": 0}
    generated = await generate_keywords(db, use_ai=False)
    mine = await db.keyword_store.find(USER_ADDED, no_id).to_list(None)
    retired = {d["keyword"].lower() async for d in
               db.keyword_store.find({"retired": True}, {"_id": 0, "keyword": 1})}
    stored = await db.keyword_store.find(
        {"added_at": {"$exists": False}, "retired": {"$ne": True}}, no_id
    ).sort([("score", -1), ("keyword", 1)]).limit(MAX_KEYWORDS * 2).to_list(MAX_KEYWORDS * 2)
    return build_active(mine, stored, generated, retired)


def _words(text: str) -> list:
    return [w for w in _SPLIT.split(text.lower()) if w]


def count_uses(keywords: list, texts: list) -> dict:
    """How many texts mention each keyword (whole words, each text counted once)."""
    phrases = {tuple(_words(k)): k for k in keywords}
    longest = max(map(len, phrases), default=0)
    counts = Counter()
    for text in texts:
        words = _words(text)
        counts.update({
            gram for size in range(1, longest + 1) for i in range(len(words) - size + 1)
            if (gram := tuple(words[i:i + size])) in phrases
        })
    return {name: counts[gram] for gram, name in phrases.items()}


async def recent_uses(db, keywords: list) -> dict:
    """Recent kept stories mentioning each keyword; the story texts are reused for a few hours."""
    if time.time() - _texts_cache["at"] > TEXTS_CACHE_S:
        since = (datetime.now(timezone.utc) - timedelta(days=USE_WINDOW_DAYS)).isoformat()
        texts = [f"{d.get('title') or ''} . {d.get('ai_summary') or ''}" async for d in
                 db.intelligence_items.find(
                     {"fetched_at": {"$gte": since}, "severity": {"$in": KEPT_SEVERITIES}},
                     {"_id": 0, "title": 1, "ai_summary": 1}).batch_size(5000)]
        _texts_cache.update({"at": time.time(), "texts": texts})
    return await asyncio.to_thread(count_uses, keywords, _texts_cache["texts"])


def weakest(active: list, uses: dict, count: int = 5) -> list:
    """Least mentioned first, then lowest score. The user's own words only if nothing else is left."""
    pool = [k for k in active if not k["mine"]] or active
    ranked = sorted(pool, key=lambda k: (uses.get(k["keyword"], 0), k["score"], k["keyword"].lower()))
    return [{**k, "uses": uses.get(k["keyword"], 0)} for k in ranked[:count]]


def exact(keyword: str) -> dict:
    return {"keyword": {"$regex": f"^{re.escape(keyword)}$", "$options": "i"}}


async def retire(db, entry: dict) -> None:
    """Take a word off the list, in every spelling. It stays stored so it can come back."""
    now = datetime.now(timezone.utc).isoformat()
    result = await db.keyword_store.update_many(
        exact(entry["keyword"]), {"$set": {"retired": True, "retired_at": now}})
    if not result.matched_count:  # built-in words may not be stored yet
        await db.keyword_store.insert_one({
            "keyword": entry["keyword"], "category": entry["type"], "score": entry["score"],
            "source": entry["source"], "created_at": now, "retired": True, "retired_at": now})


async def refresh_user_keywords(db) -> None:
    """Give the news filter the user's current words."""
    words = {d["keyword"].strip().lower() async for d in
             db.keyword_store.find(USER_ADDED, {"_id": 0, "keyword": 1})}
    current = tuple(sorted(w for w in words if w))
    if current != intelligence_filter.USER_KEYWORDS:  # same tuple object keeps its compiled matcher
        intelligence_filter.USER_KEYWORDS = current


async def user_words_for_search(db, limit: int) -> list:
    """The user's words that have waited longest for a search; marks them as searched."""
    docs = await db.keyword_store.find(
        USER_ADDED, {"_id": 0, "keyword": 1}
    ).sort([("last_searched", 1), ("added_at", -1)]).limit(limit).to_list(limit)
    words = [d["keyword"] for d in docs]
    if words:
        await db.keyword_store.update_many(
            {"keyword": {"$in": words}},
            {"$set": {"last_searched": datetime.now(timezone.utc).isoformat()}})
    return words
