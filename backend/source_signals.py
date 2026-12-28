"""Source Credibility scores and Go-Quiet alerts, built only from records the app already keeps.

Credibility (0-100, refreshed nightly into `source_credibility`):
  60% analyst star ratings on the source's stories (1-6 relevance stars, pulled towards
      the middle when few) - i.e. how useful analysts find what it sends, not proof of truth,
  40% how often another source reports the same story (same-story grouping).
  Relevance (how many stories the AI kept) is shown but never lowers the score:
  a reliable national paper sends mostly non-North-East news.

Go-Quiet (checked hourly): a normally busy source whose last 24 h fell below a quarter
of its usual day. Sources whose own fetch failed are left to Source health, so a broken
collector is never reported as silence.
"""
import logging
from datetime import datetime, timedelta, timezone
from statistics import median
from pymongo import UpdateOne

logger = logging.getLogger(__name__)

CREDIBILITY_WINDOW_DAYS = 90
RATING_WEIGHT, CORROBORATION_WEIGHT = 0.6, 0.4
RATING_MIN, RATING_MAX = 1, 6                # FeedbackWidget's six relevance stars
RATING_PRIOR, RATING_PRIOR_WEIGHT = 3.5, 5   # few ratings -> score stays near neutral
FULL_CORROBORATION = 0.4                     # 40% of its stories confirmed elsewhere = full marks
MIN_RATINGS, MIN_KEPT = 10, 10               # needs both, else "Not enough data"
HIGH_FROM, MEDIUM_FROM = 70, 40

QUIET_BASELINE_DAYS = 14
QUIET_MIN_USUAL = 5        # only sources that usually send 5+ stories a day
QUIET_FRACTION = 0.25      # quiet = under a quarter of the usual day
QUIET_REPEAT_AFTER = timedelta(hours=24)

REJECTED_TAGS = ("not_relevant",)
SOCIAL_PREFIXES = {"X/Twitter - ": "twitter", "Instagram - ": "instagram", "Facebook - ": "facebook"}


# ── Credibility ──────────────────────────────────────────────────────────────

def band_for(score):
    if score is None:
        return "insufficient"
    return "high" if score >= HIGH_FROM else "medium" if score >= MEDIUM_FROM else "low"


def credibility_score(n_ratings: int, rating_sum: float, kept: int, corroborated: int):
    """(score 0-100 or None, avg_rating or None, corroboration_rate or None)."""
    avg = rating_sum / n_ratings if n_ratings else None
    rate = corroborated / kept if kept else None
    if n_ratings < MIN_RATINGS or kept < MIN_KEPT:
        return None, avg, rate
    shrunk = (rating_sum + RATING_PRIOR * RATING_PRIOR_WEIGHT) / (n_ratings + RATING_PRIOR_WEIGHT)
    rating_part = (shrunk - RATING_MIN) / (RATING_MAX - RATING_MIN) * 100
    corr_part = min(1.0, rate / FULL_CORROBORATION) * 100
    score = RATING_WEIGHT * rating_part + CORROBORATION_WEIGHT * corr_part
    return round(max(0, min(100, score))), avg, rate


async def compute_credibility(db, now: datetime | None = None) -> list[dict]:
    """One row per source seen in the window. Database-side aggregation; never loads stories whole."""
    now = now or datetime.now(timezone.utc)
    since = (now - timedelta(days=CREDIBILITY_WINDOW_DAYS)).isoformat()
    rows: dict[str, dict] = {}

    # Same-story groups covered by 2+ different outlets. cluster_size sits only on a group's
    # lead story and counts URLs, so every member is judged by its group's distinct sources.
    confirmed = [c["_id"] async for c in db.intelligence_items.aggregate([
        {"$match": {"fetched_at": {"$gte": since}, "cluster_id": {"$nin": [None, ""]}}},
        {"$group": {"_id": "$cluster_id", "outlets": {"$addToSet": "$source"}}},
        {"$match": {"outlets.1": {"$exists": True}}},
        {"$project": {"_id": 1}},
    ], allowDiskUse=True)]

    async for g in db.intelligence_items.aggregate([
        {"$match": {"fetched_at": {"$gte": since}, "source": {"$nin": [None, ""]}}},
        {"$project": {"id": 1, "source": 1, "source_type": 1,
                      "kept": {"$cond": [{"$and": [
                          {"$eq": ["$processed", True]},
                          {"$not": [{"$in": ["not_relevant", {"$ifNull": ["$tags", []]}]}]},
                          {"$ne": ["$severity", "filtered_out"]}]}, 1, 0]},
                      "multi": {"$cond": [{"$in": ["$cluster_id", confirmed]}, 1, 0]}}},
        # Ratings are looked up from the story side: intelligence_feedback is indexed on
        # intelligence_id, while stories have no index on their own id.
        {"$lookup": {"from": "intelligence_feedback", "localField": "id", "foreignField": "intelligence_id",
                     "as": "fb", "pipeline": [{"$project": {"_id": 0, "r": {"$convert": {
                         "input": "$rating", "to": "double", "onError": None, "onNull": None}}}},
                                              {"$match": {"r": {"$ne": None}}}]}},
        {"$group": {"_id": "$source", "source_type": {"$first": "$source_type"}, "total": {"$sum": 1},
                    "kept": {"$sum": "$kept"},
                    "corroborated": {"$sum": {"$multiply": ["$kept", "$multi"]}},
                    "n_ratings": {"$sum": {"$size": "$fb"}},
                    "rating_sum": {"$sum": {"$sum": "$fb.r"}}}},
    ], allowDiskUse=True):
        rows[g["_id"]] = {"source": g["_id"], "source_type": g.get("source_type") or "rss",
                          "total": g["total"], "kept": g["kept"], "corroborated": g["corroborated"],
                          "n_ratings": g["n_ratings"], "rating_sum": g["rating_sum"] or 0.0}

    out = []
    for r in rows.values():
        score, avg, rate = credibility_score(r["n_ratings"], r["rating_sum"], r["kept"], r["corroborated"])
        out.append({
            "source": r["source"], "source_type": r["source_type"], "score": score, "band": band_for(score),
            "avg_rating": round(avg, 2) if avg is not None else None, "n_ratings": r["n_ratings"],
            "kept": r["kept"], "total": r["total"], "corroborated": r["corroborated"],
            "corroboration_rate": round(rate, 3) if rate is not None else None,
            "relevance_rate": round(r["kept"] / r["total"], 3) if r["total"] else None,
        })
    return out


async def refresh_credibility(db) -> dict:
    """Recalculate every score and replace the stored table. Never raises."""
    try:
        now = datetime.now(timezone.utc)
        rows = await compute_credibility(db, now)
        stamp = now.isoformat()
        # one round trip: thousands of single upserts got cut off by a restart mid-loop
        if rows:
            await db.source_credibility.bulk_write([
                UpdateOne({"source": r["source"]}, {"$set": {**r, "updated_at": stamp}}, upsert=True)
                for r in rows], ordered=False)
        await db.source_credibility.delete_many({"updated_at": {"$lt": stamp}})  # sources gone from the window
        scored = sum(1 for r in rows if r["score"] is not None)
        logger.info(f"Source credibility refreshed: {scored} scored of {len(rows)} sources")
        return {"sources": len(rows), "scored": scored}
    except Exception as e:
        logger.warning(f"Source credibility refresh failed: {e}")
        return {"error": str(e)}


# ── Go-Quiet ─────────────────────────────────────────────────────────────────

def day_counts(timestamps: list[datetime], now: datetime, days: int) -> list[int]:
    """Counts per rolling 24 h window ending at `now`: index 0 = last 24 h, 1 = the day before…"""
    counts = [0] * (days + 1)
    for t in timestamps:
        idx = int((now - t).total_seconds() // 86400)
        if 0 <= idx <= days:
            counts[idx] += 1
    return counts


def quiet_verdict(counts: list[int]):
    """(usual, last_24h) when the source has gone quiet, else None. counts[0] = last 24 h."""
    history = counts[1:]
    if len(history) < QUIET_BASELINE_DAYS:
        return None
    usual = median(history)
    if usual < QUIET_MIN_USUAL:
        return None
    return (usual, counts[0]) if counts[0] < QUIET_FRACTION * usual else None


def health_key_for(source: str, telegram_names: dict[str, str]) -> list[str]:
    """Source health keys that could belong to a story's source name (first match wins)."""
    if source.startswith("t.me/"):
        name = telegram_names.get(source[5:].lower())
        return [f"telegram:{name}"] if name else []
    for prefix, platform in SOCIAL_PREFIXES.items():
        if source.startswith(prefix):
            return [f"apify:{platform}"]
    return [f"rss:{source}", f"youtube:{source}", f"web:{source}"]


def collection_ok(doc: dict | None, now: datetime) -> bool:
    """True only when our own fetching of this source is known to be working over the last 24 h."""
    if not doc:
        return False  # can't tell whether silence is theirs or ours
    from source_health import health_status
    try:
        if health_status(doc, now) != "ok":
            return False
    except Exception:
        return False
    return (doc.get("last_error_at") or "") < (now - timedelta(hours=24)).isoformat()


async def find_quiet_sources(db, now: datetime | None = None) -> list[dict]:
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(days=QUIET_BASELINE_DAYS + 1)
    stamps: dict[str, list[datetime]] = {}
    # Low-severity stories are deleted after 3 days, so they are left out of every day alike.
    async for d in db.intelligence_items.find(
            {"fetched_at": {"$gte": since.isoformat()}, "source": {"$nin": [None, ""]},
             "severity": {"$ne": "low"}},
            {"_id": 0, "source": 1, "fetched_at": 1}):
        try:
            t = datetime.fromisoformat(d["fetched_at"])
        except (TypeError, ValueError):
            continue
        stamps.setdefault(d["source"], []).append(t if t.tzinfo else t.replace(tzinfo=timezone.utc))

    candidates = []
    for source, ts in stamps.items():
        if any(source.startswith(p) for p in SOCIAL_PREFIXES):
            continue  # social accounts are fetched in batches days apart, so daily counts mean nothing
        verdict = quiet_verdict(day_counts(ts, now, QUIET_BASELINE_DAYS))
        if verdict:
            candidates.append((source, *verdict))
    if not candidates:
        return []

    tg = {(c.get("username") or "").lstrip("@").lower(): c.get("name") or c.get("username")
          async for c in db.telegram_channels.find({}, {"_id": 0, "username": 1, "name": 1})}
    health = {h["key"]: h async for h in db.source_health.find({}, {"_id": 0})}
    out = []
    for source, usual, last in candidates:
        doc = next((health[k] for k in health_key_for(source, tg) if k in health), None)
        if collection_ok(doc, now):
            out.append({"source": source, "usual_per_day": usual, "last_24h": last})
    return sorted(out, key=lambda r: r["last_24h"] / r["usual_per_day"])


_last_quiet: dict = {}  # latest hourly result, served to the admin page without a fresh scan


async def cached_quiet_sources(db) -> list[dict]:
    """The hourly check's result; recalculates only if it is missing or over 2 hours old."""
    at = _last_quiet.get("at")
    if at and datetime.now(timezone.utc) - at < timedelta(hours=2):
        return _last_quiet["sources"]
    sources = await find_quiet_sources(db)
    _last_quiet.update(at=datetime.now(timezone.utc), sources=sources)
    return sources


async def alert_quiet_sources(db) -> int:
    """Notify admins and analysts once a day per quiet source. Never raises; returns alerts sent."""
    try:
        quiet = await find_quiet_sources(db)
        _last_quiet.update(at=datetime.now(timezone.utc), sources=quiet)
        if not quiet:
            return 0
        from utils.notifications import create_and_dispatch_notification
        users = await db.users.find({"role": {"$in": ["admin", "analyst"]}, "is_active": True},
                                    {"_id": 0, "id": 1, "role": 1}).to_list(None)
        # Admins land on the Gone-quiet list; analysts can't open that page, so they land on the feed.
        groups = [(link, [u["id"] for u in users if (u.get("role") == "admin") == is_admin])
                  for link, is_admin in (("/admin", True), ("/feed", False))]
        groups = [(link, ids) for link, ids in groups if ids]
        if not groups:
            return 0
        since = (datetime.now(timezone.utc) - QUIET_REPEAT_AFTER).isoformat()
        sent = 0
        for q in quiet:
            source_id = f"go_quiet:{q['source']}"
            if await db.notifications.find_one({"source_id": source_id, "created_at": {"$gte": since}}):
                continue
            usual = q["usual_per_day"]
            for link, ids in groups:
                await create_and_dispatch_notification(
                    notif_type="SYSTEM_ALERT",
                    title=f"Gone quiet: {q['source']}",
                    body=(f"{q['last_24h']} stories in the last 24 hours against a usual {usual:g} a day. "
                          f"Our collection from this source is working, so the silence is at their end."),
                    payload={"source": q["source"], "usual_per_day": usual, "last_24h": q["last_24h"]},
                    deep_link=link, source_type="system", source_id=source_id, created_by=None,
                    recipient_user_ids=ids)
            sent += 1
        return sent
    except Exception as e:
        logger.warning(f"Go-quiet check failed: {e}")
        return 0
