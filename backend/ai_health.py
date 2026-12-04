"""Tells administrators when AI grading has stopped or is on the backup model.

News stays hidden until it is graded, so a silent AI failure looks like "no news"
(1-3 Dec 2026: the AI model was withdrawn and nobody was told)."""
import logging
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)

MIN_FAILED = 3  # nothing graded and this many failures is an outage (a rate-limited cycle stops at 3)
REPEAT_AFTER = timedelta(hours=12)
BACKUP_WINDOW_S = 3600


def health_problem(graded: int, failed: int, last_error: str, on_backup: bool):
    """(alert id, title, body) for the admins, or None when grading is healthy."""
    if graded == 0 and failed >= MIN_FAILED:
        return ("ai_grading_stopped", "AI grading has stopped: new news is not being shown",
                f"News is still being collected but the AI could not grade any of it. "
                f"Check the balance at openrouter.ai/credits first. Last error: {last_error or 'unknown'}")
    if on_backup:
        return ("ai_backup_model", "Main AI model withdrawn: the app is using its backup",
                "News is still being graded, by a costlier backup model. The main model needs replacing.")
    return None


async def alert_if_unhealthy(graded: int, failed: int, last_error: str) -> None:
    """Notify admins at most once per REPEAT_AFTER per problem. Never raises."""
    try:
        from llm_client import backup_model_used_within
        problem = health_problem(graded, failed, last_error, backup_model_used_within(BACKUP_WINDOW_S))
        if not problem:
            return
        from shared import db
        from utils.notifications import create_and_dispatch_notification
        source_id, title, body = problem
        since = (datetime.now(timezone.utc) - REPEAT_AFTER).isoformat()
        if await db.notifications.find_one({"source_id": source_id, "created_at": {"$gte": since}}):
            return
        admins = await db.users.find({"role": "admin", "is_active": True}, {"id": 1, "_id": 0}).to_list(None)
        if not admins:
            return
        await create_and_dispatch_notification(
            notif_type="SYSTEM_ALERT", title=title, body=body, payload={}, deep_link="/admin",
            source_type="system", source_id=source_id, created_by=None,
            recipient_user_ids=[a["id"] for a in admins])
    except Exception as e:
        logger.warning(f"AI health alert failed: {e}")
