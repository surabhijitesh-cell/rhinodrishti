"""Keyword Engine endpoints."""
import re
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

import keyword_bank
from keyword_engine import MAX_KEYWORDS
from shared import db, logger
from utils.roles import require_analyst_or_admin

router = APIRouter()

SEARCH_LIMIT = 200
VALID_TYPES = ["primary", "entity", "geo", "cross_border", "emerging", "expanded"]


@router.get("/keywords")
async def get_keywords(
    type: Optional[str] = None,
    min_score: int = Query(0, ge=0, le=100),
    limit: int = Query(100, ge=1, le=500),
):
    """The active list: the user's own words first, then the best-scored others."""
    active = await keyword_bank.active_keywords(db)
    result = [k for k in active if k["score"] >= min_score and (not type or k["type"] == type)][:limit]
    type_counts = {}
    for k in result:
        type_counts[k["type"]] = type_counts.get(k["type"], 0) + 1
    return {
        "keywords": result,
        "count": len(result),
        "type_breakdown": type_counts,
        "capacity": MAX_KEYWORDS,
        "stored_total": await db.keyword_store.estimated_document_count(),
    }


@router.get("/keywords/search")
async def search_keywords(q: str = Query(..., min_length=2, max_length=100)):
    """Search every stored keyword, not only the active list."""
    active = {k["keyword"].lower(): k for k in await keyword_bank.active_keywords(db)}
    term = q.strip().lower()
    match = {"keyword": {"$regex": re.escape(term), "$options": "i"}}
    docs = await db.keyword_store.find(match, {"_id": 0}).sort("score", -1).limit(SEARCH_LIMIT).to_list(SEARCH_LIMIT)
    found = {k: {**v, "status": "active"} for k, v in active.items() if term in k}
    for d in docs:
        found.setdefault(d["keyword"].lower(), {
            **keyword_bank.to_entry(d), "status": "retired" if d.get("retired") else "background"})
    total = await db.keyword_store.count_documents(match)
    return {
        "keywords": sorted(found.values(), key=lambda k: (k["status"] != "active", -k["score"], k["keyword"].lower())),
        "total": max(total, len(found)),
    }


@router.get("/keywords/replacements", dependencies=[Depends(require_analyst_or_admin)])
async def suggest_replacements():
    """The active words mentioned least in recent stories, lowest score first among equals."""
    active = await keyword_bank.active_keywords(db)
    uses = await keyword_bank.recent_uses(db, [k["keyword"] for k in active])
    return {"candidates": keyword_bank.weakest(active, uses), "days": keyword_bank.USE_WINDOW_DAYS}


@router.post("/keywords/refresh", dependencies=[Depends(require_analyst_or_admin)])
async def refresh_keywords():
    """Runs the AI keyword refresh (two short model calls) and reports the
    outcome, or HTTP 502 if the AI steps failed and produced nothing."""
    from keyword_engine import generate_keywords, store_keywords_to_db, _keyword_cache

    _keyword_cache["generated_at"] = None
    _keyword_cache["keywords"] = []

    report: dict = {}
    keywords = await generate_keywords(db, use_ai=True, ai_report=report)
    emerging = report.get("emerging", [])
    expanded = report.get("expanded", [])
    errors = report.get("errors", [])
    if errors and not emerging and not expanded:
        _keyword_cache["generated_at"] = None  # don't cache a keyword set built without AI
        raise HTTPException(status_code=502, detail=f"AI keyword refresh failed: {errors[0]}")

    existing = {
        (d.get("keyword") or "").lower()
        async for d in db.keyword_store.find({}, {"_id": 0, "keyword": 1})
    }
    kept = {k["keyword"].lower() for k in keywords}
    ai_names = {k["keyword"].lower() for k in emerging + expanded}
    added = len((ai_names & kept) - existing)

    await store_keywords_to_db(db, keywords)
    logger.info(f"Keyword refresh complete: {len(keywords)} keywords stored, {added} new")
    return {
        "added": added,
        "emerging": [k["keyword"] for k in emerging],
        "expanded": [k["keyword"] for k in expanded],
    }


@router.post("/keywords/add", dependencies=[Depends(require_analyst_or_admin)])
async def add_keyword_manually(body: dict):
    """Put a word on the user's list, even if the app already knew it.

    409 detail is {"reason": "exists" | "full", "message": ...}. When the list is full,
    `replace` names the active word to swap out.
    """
    keyword = str(body.get("keyword") or "").strip()
    if not 2 <= len(keyword) <= 80:
        raise HTTPException(status_code=400, detail="Keyword must be 2 to 80 characters")

    kw_type = body.get("type", "primary")
    score = body.get("score", 60)
    if not isinstance(score, int) or score < 1 or score > 100:
        raise HTTPException(status_code=400, detail="Score must be integer 1-100")
    if kw_type not in VALID_TYPES:
        raise HTTPException(status_code=400, detail=f"Type must be one of {VALID_TYPES}")

    active = {k["keyword"].lower(): k for k in await keyword_bank.active_keywords(db)}
    current = active.get(keyword.lower())
    if current and current["mine"]:
        raise HTTPException(status_code=409, detail={
            "reason": "exists", "message": f"'{current['keyword']}' is already on your list"})

    now = datetime.now(timezone.utc).isoformat()
    replaced = None
    if not current and len(active) >= MAX_KEYWORDS:
        replaced = active.get(str(body.get("replace") or "").strip().lower())
        if not replaced:
            raise HTTPException(status_code=409, detail={
                "reason": "full", "message": f"The list is full ({MAX_KEYWORDS} keywords)"})

    known = await db.keyword_store.find_one(keyword_bank.exact(keyword), {"_id": 0, "keyword": 1})
    # Every spelling of a known word is claimed, so no copy differing only in capitals stays behind.
    await db.keyword_store.update_many(
        keyword_bank.exact(keyword),
        {"$set": {"category": kw_type, "score": score, "source": "manual", "added_at": now},
         "$unset": {"retired": ""}},
    ) if known else await db.keyword_store.insert_one({
        "keyword": keyword, "category": kw_type, "score": score, "source": "manual", "added_at": now})
    if replaced:
        await keyword_bank.retire(db, replaced)
    await keyword_bank.refresh_user_keywords(db)

    shown = known["keyword"] if known else keyword
    logger.info(f"Keyword added by user: '{shown}' type={kw_type} score={score}"
                + (f", replacing '{replaced['keyword']}'" if replaced else ""))
    message = f"'{shown}' is now on your list"
    if replaced:
        message += f", in place of '{replaced['keyword']}'"
    return {"message": message, "keyword": shown, "type": kw_type, "score": score}


@router.post("/keywords/remove", dependencies=[Depends(require_analyst_or_admin)])
async def remove_keyword(body: dict):
    """Take any word off the list. It stays stored and can be added back."""
    keyword = str(body.get("keyword") or "").strip()
    active = {k["keyword"].lower(): k for k in await keyword_bank.active_keywords(db)}
    entry = active.get(keyword.lower())
    if not entry:
        raise HTTPException(status_code=404, detail=f"'{keyword}' is not on the list")
    await keyword_bank.retire(db, entry)
    await keyword_bank.refresh_user_keywords(db)
    logger.info(f"Keyword removed by user: '{entry['keyword']}'")
    return {"message": f"'{entry['keyword']}' removed. Search for it to bring it back."}
