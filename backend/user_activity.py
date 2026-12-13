"""
User activity tracking: login sessions + action log (relevance ratings,
manual uploads, training actions). Backs the User Management > Activity tab
(Currently Online + date-range Activity Report) and the Monday 08:00 IST
weekly report reminder.
"""
import re
import uuid
from datetime import date, datetime, timezone, timedelta
from typing import Optional

from brief_periods import IST
from shared import db, user_sessions_col, user_action_log_col, logger

ONLINE_THRESHOLD_MIN = 5
AWAY_THRESHOLD_MIN = 30

# Counted activity. Anything else in user_action_log (e.g. analytics_export) is audit trail only.
ACTION_TYPES = ("relevance_rating", "manual_upload", "training_action")

# Real use: the browser reports whether the mouse or keyboard was used in the last
# few minutes; a longer silence than this between two such reports is not counted.
USE_GAP_LIMIT_MS = 5 * 60 * 1000

_AUTOMATED_AGENT = re.compile(r"^(curl|wget|python|httpx|go-http|node|axios)", re.I)


def is_automated_agent(user_agent: str) -> bool:
    """Health checks and scripts, as opposed to a person's browser."""
    return not user_agent or bool(_AUTOMATED_AGENT.match(user_agent))


def ist_day_bounds(date_from: str, date_to: str) -> tuple[str, str]:
    """[start of date_from, end of date_to) in IST, as the UTC text stored in Mongo.
    Raises ValueError for anything that is not a calendar date."""
    first, last = date.fromisoformat(date_from), date.fromisoformat(date_to) + timedelta(days=1)
    return tuple(datetime(d.year, d.month, d.day, tzinfo=IST).astimezone(timezone.utc).isoformat()
                 for d in (first, last))


async def start_session(user: dict, ip_address: str, user_agent: str = "") -> str:
    """Create a new login session record. Returns the session_id to embed in the JWT."""
    session_id = str(uuid.uuid4())
    now_iso = datetime.now(timezone.utc).isoformat()
    await user_sessions_col.insert_one({
        "id": session_id,
        "user_id": user["id"],
        "username": user["username"],
        "role": user.get("role", "viewer"),
        "iod": user.get("iod", "IOD-1"),
        "login_at": now_iso,
        "last_activity_at": now_iso,
        "logout_at": None,
        "ip_address": ip_address or "",
        "automated": is_automated_agent(user_agent),
    })
    return session_id


def _real_use_update(now: datetime, in_use: bool) -> list:
    """Adds the time since the last in-use report to that IST day's real use."""
    fields = {"last_activity_at": now.isoformat(), "use_tracked": True}
    if in_use:
        now_ms = int(now.timestamp() * 1000)
        day = f"use_seconds.{now.astimezone(IST).date().isoformat()}"
        gap = {"$subtract": [now_ms, {"$ifNull": ["$last_use_ms", now_ms]}]}
        counts = {"$and": [{"$gt": [gap, 0]}, {"$lte": [gap, USE_GAP_LIMIT_MS]}]}
        fields[day] = {"$add": [{"$ifNull": [f"${day}", 0]},
                                {"$cond": [counts, {"$divide": [gap, 1000]}, 0]}]}
        fields["last_use_ms"] = {"$max": ["$last_use_ms", now_ms]}
    return [{"$set": fields}]


async def touch_session(session_id: str, in_use: Optional[bool] = None) -> None:
    """Bump a session's last-activity timestamp. Called on every authenticated
    request. in_use is the browser's real-use report; None when it sent none
    (scripts, older tabs). Never raises — a tracking failure must not break the request."""
    if not session_id:
        return
    now = datetime.now(timezone.utc)
    update = {"$set": {"last_activity_at": now.isoformat()}} if in_use is None else _real_use_update(now, in_use)
    try:
        await user_sessions_col.update_one({"id": session_id}, update)
    except Exception as e:
        logger.warning(f"Session touch failed for {session_id}: {e}")


async def end_session(session_id: str) -> None:
    """Mark a session logged out (precise online/duration signal instead of
    waiting for the away/offline staleness threshold)."""
    if not session_id:
        return
    try:
        await user_sessions_col.update_one(
            {"id": session_id},
            {"$set": {"logout_at": datetime.now(timezone.utc).isoformat()}},
        )
    except Exception as e:
        logger.warning(f"Session end failed for {session_id}: {e}")


async def log_action(user: dict, action_type: str, detail: str) -> None:
    """Record one attributed action: relevance_rating | manual_upload | training_action.
    Never raises — logging must not block the action it's recording."""
    try:
        await user_action_log_col.insert_one({
            "id": str(uuid.uuid4()),
            "user_id": user["id"],
            "username": user["username"],
            "action_type": action_type,
            "detail": detail[:300],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
    except Exception as e:
        logger.warning(f"Action log failed for {user.get('username')}: {e}")


async def get_online_sessions() -> list[dict]:
    """Sessions active in the last AWAY_THRESHOLD_MIN minutes, not logged out.
    status: 'online' (<=5 min) or 'away' (<=30 min)."""
    now = datetime.now(timezone.utc)
    cutoff = (now - timedelta(minutes=AWAY_THRESHOLD_MIN)).isoformat()
    online_cutoff = (now - timedelta(minutes=ONLINE_THRESHOLD_MIN)).isoformat()

    cursor = user_sessions_col.find(
        {"logout_at": None, "last_activity_at": {"$gte": cutoff}},
        {"_id": 0},
    ).sort("last_activity_at", -1)

    results = []
    async for s in cursor:
        status = "online" if s["last_activity_at"] >= online_cutoff else "away"
        results.append({**s, "status": status})
    return results


def session_end(session: dict) -> str:
    return session.get("logout_at") or session["last_activity_at"]


def _duration_minutes(login_at: str, end_at: str) -> float:
    try:
        start = datetime.fromisoformat(login_at)
        end = datetime.fromisoformat(end_at)
        return round((end - start).total_seconds() / 60, 1)
    except (ValueError, TypeError):
        return 0.0


async def build_activity_report(date_from: str, date_to: str) -> dict:
    """Per-user breakdown of sessions + attributed actions from date_from to date_to,
    both included, as IST days (ISO date strings, e.g. '2026-09-01'). A session counts toward the range if
    it started within it; a session's duration is login_at -> logout_at, or
    login_at -> last_activity_at if never logged out (approximation for
    browser-closed / token-expired sessions)."""
    range_start, range_end = ist_day_bounds(date_from, date_to)

    sessions_by_user: dict[str, list[dict]] = {}
    async for s in user_sessions_col.find(
        {"login_at": {"$gte": range_start, "$lt": range_end}}, {"_id": 0}
    ).sort("login_at", 1):
        end_at = session_end(s)
        sessions_by_user.setdefault(s["username"], []).append({
            "login_at": s["login_at"],
            "logout_at": s.get("logout_at"),
            "duration_minutes": _duration_minutes(s["login_at"], end_at),
            "ip_address": s.get("ip_address", ""),
        })

    action_counts: dict[str, dict[str, int]] = {}
    async for a in user_action_log_col.find(
        {"timestamp": {"$gte": range_start, "$lt": range_end}, "action_type": {"$in": list(ACTION_TYPES)}}, {"_id": 0}
    ):
        counts = action_counts.setdefault(a["username"], {
            "relevance_rating": 0, "manual_upload": 0, "training_action": 0,
        })
        if a["action_type"] in counts:
            counts[a["action_type"]] += 1

    usernames = sorted(set(sessions_by_user) | set(action_counts))

    # Current IOD per user (not the IOD at the time of each session) — this
    # is a summary of who's on the platform now, grouped by their present
    # collection centre. Falls back to the static registry for the handful
    # of users created before the `iod` field existed.
    iod_by_username: dict[str, str] = {}
    if usernames:
        async for u in db.users.find({"username": {"$in": usernames}}, {"_id": 0, "username": 1, "iod": 1}):
            iod = u.get("iod")
            if not iod:
                from iod_registry import resolve_user_iod
                iod = resolve_user_iod(u["username"])
            iod_by_username[u["username"]] = iod

    per_user = []
    for username in usernames:
        sessions = sessions_by_user.get(username, [])
        counts = action_counts.get(username, {
            "relevance_rating": 0, "manual_upload": 0, "training_action": 0,
        })
        per_user.append({
            "username": username,
            "iod": iod_by_username.get(username, "IOD-1"),
            "login_count": len(sessions),
            "total_active_minutes": round(sum(s["duration_minutes"] for s in sessions), 1),
            "sessions": sessions,
            "relevance_ratings_given": counts["relevance_rating"],
            "manual_uploads": counts["manual_upload"],
            "training_actions": counts["training_action"],
        })

    return {
        "date_from": date_from,
        "date_to": date_to,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "users": per_user,
    }
