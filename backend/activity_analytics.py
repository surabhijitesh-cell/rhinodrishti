"""
User Activity Analytics: weekly figures behind the analytics screen, its A3 PDF
and its CSV. Reads the same records (user_sessions, user_action_log) with the
same counting rules as the weekly User Activity report in user_activity.py, so
the numbers match it. Stores nothing.
"""
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from brief_periods import IST
from shared import db, user_action_log_col, user_sessions_col
from user_activity import ACTION_TYPES, _duration_minutes, ist_day_bounds, session_end

WEEK_PRESETS = (4, 8, 12, 26)
DEFAULT_WEEKS = 8
MAX_WEEKS = 53
COUNT_FIELDS = ("logins", "reported_minutes", "corrected_minutes", "ratings", "uploads", "training")
OVERLAP_FLAG_MINUTES = 60
SHORT_LOGIN_MINUTES = 1
INACTIVE_WEEKS = 4
CONCENTRATION_SHARE = 0.8

# One colour per account, given out by first recorded activity so it never changes.
PALETTE = (
    "#2A7F7B", "#D9902F", "#4F74A8", "#CF5F4B", "#7A8B3C", "#8A5A83", "#4FA3B8", "#A8763E",
    "#5B6B8C", "#B8465F", "#3F8F5F", "#C9A63C", "#6E5AA0", "#7F9C92", "#E08A6D", "#35566B",
    "#9AA54B", "#A06A6A", "#5E9BD1", "#6B6B4F",
)
UNUSED_COLOUR = "#9CA3AF"


class PeriodError(ValueError):
    """The chosen period cannot be shown; the message is meant for the user."""


# ── Weeks ────────────────────────────────────────────────────────────────────

def _week(start: date, end: date, today: date) -> dict:
    full = start.weekday() == 0 and end == start + timedelta(days=6)
    return {"start": start, "end": end, "complete": full and end < today}


def last_completed_weeks(count: int, today: date) -> list[dict]:
    this_monday = today - timedelta(days=today.weekday())
    return [_week(this_monday - timedelta(weeks=n), this_monday - timedelta(weeks=n - 1, days=1), today)
            for n in range(count, 0, -1)]


def custom_weeks(date_from: date, date_to: date, today: date, include_partial: bool) -> list[dict]:
    """Monday-Sunday weeks covering the range; the first and last are cut to it."""
    if date_from > date_to:
        raise PeriodError("The start date must not be after the end date.")
    if date_to > today:
        raise PeriodError("The end date cannot be in the future.")
    if (date_to - date_from).days > MAX_WEEKS * 7:
        raise PeriodError(f"Choose a period of {MAX_WEEKS} weeks or less.")
    weeks, start = [], date_from
    while start <= date_to:
        end = min(start + timedelta(days=6 - start.weekday()), date_to)
        weeks.append(_week(start, end, today))
        start = end + timedelta(days=1)
    if not include_partial:
        weeks = [w for w in weeks if w["complete"]]
    if not weeks:
        raise PeriodError("There is no complete Monday-Sunday week in this range. "
                          "Widen the range or include partial weeks.")
    return weeks


def preceding_weeks(weeks: list[dict], today: date) -> list[dict]:
    """The equivalent period just before: same number of weeks, same cut-offs."""
    calendar_weeks = ((weeks[-1]["start"] - timedelta(days=weeks[-1]["start"].weekday()))
                      - (weeks[0]["start"] - timedelta(days=weeks[0]["start"].weekday()))).days // 7 + 1
    shift = timedelta(weeks=calendar_weeks)
    return [_week(w["start"] - shift, w["end"] - shift, today) for w in weeks]


def week_label(start: date, end: date) -> str:
    if start == end:
        return f"{start.day} {start:%b}"
    if start.month == end.month:
        return f"{start.day}–{end.day} {end:%b}"
    return f"{start.day} {start:%b}–{end.day} {end:%b}"


# ── Counting ─────────────────────────────────────────────────────────────────

def _instant(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, tzinfo=IST)


def _union_minutes(intervals) -> float:
    total, reach = 0.0, None
    for start, end in sorted(intervals):
        start = start if reach is None else max(start, reach)
        if end > start:
            total += (end - start).total_seconds() / 60
        reach = end if reach is None else max(reach, end)
    return total


def corrected_minutes(sessions: list[dict], start: date, end: date) -> float:
    """Active minutes with overlapping logins counted once and time cut at the
    period's edges. Logins that measure real use contribute that instead."""
    lo, hi = _instant(start), _instant(end + timedelta(days=1))
    intervals, measured = [], 0.0
    for s in sessions:
        if s.get("use_tracked"):
            measured += sum(sec for day, sec in (s.get("use_seconds") or {}).items()
                            if start.isoformat() <= day <= end.isoformat()) / 60
            continue
        a = max(datetime.fromisoformat(s["login_at"]), lo)
        b = min(datetime.fromisoformat(session_end(s)), hi)
        if b > a:
            intervals.append((a, b))
    return round(_union_minutes(intervals) + measured, 1)


def _logins_in(sessions: list[dict], start: date, end: date) -> list[dict]:
    lo, hi = ist_day_bounds(start.isoformat(), end.isoformat())
    return [s for s in sessions if lo <= s["login_at"] < hi]


def _flags(cell: dict, start: date, end: date) -> list[str]:
    possible = ((end - start).days + 1) * 24 * 60
    flags = []
    if cell["reported_minutes"] > possible:
        flags.append("over_limit")
    if cell["reported_minutes"] - cell["corrected_minutes"] >= OVERLAP_FLAG_MINUTES:
        flags.append("overlap")
    return flags


def _user_week(sessions: list[dict], days: dict, week: dict) -> dict:
    start, end = week["start"], week["end"]
    logins = _logins_in(sessions, start, end)
    counts = dict.fromkeys(ACTION_TYPES, 0)
    for day, by_type in days.items():
        if start.isoformat() <= day <= end.isoformat():
            counts = {t: counts[t] + by_type.get(t, 0) for t in ACTION_TYPES}
    cell = {
        "logins": len(logins),
        "reported_minutes": round(sum(_duration_minutes(s["login_at"], session_end(s)) for s in logins), 1),
        "corrected_minutes": corrected_minutes(sessions, start, end),
        "ratings": counts["relevance_rating"],
        "uploads": counts["manual_upload"],
        "training": counts["training_action"],
    }
    return {**cell, "flags": _flags(cell, start, end)}


def _sum_cells(cells) -> dict:
    present = [c for c in cells if c]
    return {f: round(sum(c[f] for c in present), 1) if f.endswith("minutes") else sum(c[f] for c in present)
            for f in COUNT_FIELDS}


def _is_active(cell) -> bool:
    return bool(cell) and any(cell[f] for f in COUNT_FIELDS if f != "corrected_minutes")


def recording_status(week: dict, recording_start, data: dict) -> str:
    """full | partial (recording began mid-week) | none (nothing was recorded at all)."""
    if recording_start is None or week["end"] < recording_start.date():
        return "none"
    lo, hi = ist_day_bounds(week["start"].isoformat(), week["end"].isoformat())
    has_login = any(s["login_at"] < hi and session_end(s) >= lo for s in data["sessions"])
    has_action = any(week["start"].isoformat() <= day <= week["end"].isoformat()
                     for _, day in data["action_days"])
    if not has_login and not has_action:
        return "none"
    return "partial" if week["start"] < recording_start.date() else "full"


def _existed(user: dict, week: dict) -> bool:
    created = user.get("created_at")
    if not created:
        return False
    created_at = created if isinstance(created, datetime) else datetime.fromisoformat(str(created).replace("Z", "+00:00"))
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    return created_at < _instant(week["end"] + timedelta(days=1))


def assign_colours(first_seen: dict) -> dict:
    ordered = sorted(first_seen, key=lambda u: (first_seen[u], u))
    return {u: PALETTE[i % len(PALETTE)] for i, u in enumerate(ordered)}


def build_rows(data: dict, weeks: list[dict]) -> list[dict]:
    """One row per account, with one cell per week. A cell is None when there is
    no data (account or recording did not exist), and zeros when simply unused."""
    sessions, days = defaultdict(list), defaultdict(dict)
    for s in data["sessions"]:
        sessions[s["username"]].append(s)
    for (username, day), by_type in data["action_days"].items():
        days[username][day] = by_type
    first_seen = data["first_seen"]
    colours = assign_colours(first_seen)
    period_end = ist_day_bounds(weeks[-1]["end"].isoformat(), weeks[-1]["end"].isoformat())[1]
    recorded = [w["recording"] != "none" for w in weeks]
    rows = []
    for username in sorted(set(data["users"]) | set(first_seen), key=str.lower):
        user = data["users"].get(username, {})
        cells = []
        for week, has_records in zip(weeks, recorded):
            cell = _user_week(sessions[username], days[username], week)
            known = has_records and (_is_active(cell) or _existed(user, week))
            cells.append(cell if known else None)
        rows.append({
            "username": username,
            "iod": user.get("iod", "IOD-1"),
            "colour": colours.get(username, UNUSED_COLOUR),
            "ever_active": first_seen.get(username, "~") < period_end,
            "weeks": cells,
            "totals": _sum_cells(cells),
        })
    return rows


def sort_rows(rows: list[dict], sort: str, hours: str) -> list[dict]:
    if sort == "username":
        return rows
    field = f"{hours}_minutes" if sort == "hours" else sort
    return sorted(rows, key=lambda r: (-r["totals"][field], r["username"].lower()))


# ── Words: observations and data notes ───────────────────────────────────────

def _names(names: list[str], limit: int = 6) -> str:
    extra = len(names) - limit
    return ", ".join(names[:limit]) + (f" and {extra} more" if extra > 0 else "")


def _plural(n: int, word: str) -> str:
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def _ratings_change(weeks: list[dict]) -> list[str]:
    usable = [w for w in weeks if w["complete"] and w["recording"] == "full"]
    if len(usable) < 2 or usable[-1]["start"] - usable[-2]["start"] != timedelta(weeks=1):
        return []
    prev, last = usable[-2], usable[-1]
    a, b = prev["totals"]["ratings"], last["totals"]["ratings"]
    if a == 0:
        return [f"Ratings in {last['label']}: {b:,}. There were none in {prev['label']}."]
    if a == b:
        return [f"Ratings were unchanged in {last['label']} from {prev['label']} ({b:,})."]
    return [f"Ratings {'rose' if b > a else 'fell'} {abs(b - a) / a:.1%} in {last['label']} ({b:,}) "
            f"from {prev['label']} ({a:,})."]


def _ratings_share(rows: list[dict]) -> list[str]:
    raters = sorted((r for r in rows if r["totals"]["ratings"]), key=lambda r: -r["totals"]["ratings"])
    total = sum(r["totals"]["ratings"] for r in raters)
    if len(raters) < 2:
        return []
    top, running, needed = raters[0], 0, 0
    for r in raters:
        running, needed = running + r["totals"]["ratings"], needed + 1
        if running >= total * CONCENTRATION_SHARE:
            break
    active = sum(any(_is_active(c) for c in r["weeks"]) for r in rows)
    share = (f"{top['username']} recorded {top['totals']['ratings'] / total:.1%} of all ratings "
             f"({top['totals']['ratings']:,} of {total:,}).")
    return [share] if needed == 1 else [
        share,
        f"{_plural(needed, 'account')} of {active:,} active recorded {running / total:.1%} of all ratings.",
    ]


def _inactive(rows: list[dict], weeks: list[dict]) -> list[str]:
    recent = [i for i, w in enumerate(weeks) if w["complete"] and w["recording"] != "none"][-INACTIVE_WEEKS:]
    if not recent:
        return []
    names = [r["username"] for r in rows
             if all(r["weeks"][i] is not None and not _is_active(r["weeks"][i]) for i in recent)]
    if not names:
        return []
    span = "week" if len(recent) == 1 else f"{len(recent)} completed weeks"
    return [f"{_plural(len(names), 'account')} had no recorded activity in the last {span} shown: {_names(names)}."]


def build_observations(rows: list[dict], weeks: list[dict]) -> list[str]:
    out = _ratings_change(weeks) + _ratings_share(rows) + _inactive(rows, weeks)
    with_logins = [w for w in weeks if w["recording"] != "none" and w["totals"]["logins"]]
    if len(with_logins) > 1:
        peak = max(with_logins, key=lambda w: w["totals"]["logins"])
        out.append(f"Logins peaked in {peak['label']} ({peak['totals']['logins']:,}).")
    over = [r["username"] for r in rows for c in r["weeks"] if c and "over_limit" in c["flags"]]
    if over:
        out.append(f"Measurement anomaly: reported active time exceeds the hours available in "
                   f"{_plural(len(over), 'account-week')} ({_names(sorted(set(over)))}).")
    return out


def build_notes(rows: list[dict], weeks: list[dict], data: dict, hidden_partial: bool) -> list[str]:
    names = {r["username"] for r in rows}
    logins = [s for s in data["sessions"] if s["username"] in names
              and any(_logins_in([s], w["start"], w["end"]) for w in weeks)]
    notes = []
    start = data["recording_start"]
    if start and any(w["recording"] == "partial" or w["end"] < start.date() for w in weeks):
        notes.append(f"Activity recording began on {start.day} {start:%b %Y}; earlier days have no data.")
    gaps = [w["label"] for w in weeks if w["recording"] == "none" and start and w["end"] >= start.date()]
    if gaps:
        notes.append(f"No records at all for {_names(gaps)}: shown as missing, not zero.")
    if hidden_partial:
        notes.append("Partial weeks in the chosen range are left out.")
    if any(r["totals"]["reported_minutes"] for r in rows):
        notes.append("Reported active time runs from login to the last automatic refresh, so open unattended tabs and "
                     "overlapping logins inflate it. The corrected figure counts overlaps once and splits time at "
                     "the week boundary; for logins that measure real use it counts only time in use.")
    short = sum(_duration_minutes(s["login_at"], session_end(s)) < SHORT_LOGIN_MINUTES for s in logins)
    if short:
        auto = sum(bool(s.get("automated")) for s in logins)
        known = f"; {auto:,} of all logins are confirmed as automated" if auto else ""
        notes.append(f"{short:,} of {_plural(len(logins), 'login')} lasted under a minute. Automated health checks also "
                     f"sign in, so some of these are probably not people{known}.")
    repeats = sum(n for u, n in data["repeat_ratings"].items() if u in names)
    if repeats:
        notes.append(f"Ratings count every submission; {repeats:,} were the same account rating the same item again.")
    notes.append("IOD is each account's current IOD.")
    return notes


# ── Assembly ─────────────────────────────────────────────────────────────────

def _with_status(weeks: list[dict], data: dict) -> list[dict]:
    return [{**w, "label": week_label(w["start"], w["end"]),
             "recording": recording_status(w, data["recording_start"], data)} for w in weeks]


def _select(rows: list[dict], iod: str | None, usernames: list[str] | None) -> list[dict]:
    return [r for r in rows if (not iod or r["iod"] == iod) and (not usernames or r["username"] in usernames)]


def _kpis(rows: list[dict]) -> dict:
    return {**_sum_cells(r["totals"] for r in rows),
            "active_users": sum(any(_is_active(c) for c in r["weeks"]) for r in rows)}


def build_comparison(rows: list[dict], weeks: list[dict]) -> dict:
    period = f"{weeks[0]['start'].isoformat()} to {weeks[-1]['end'].isoformat()}"
    if any(w["recording"] != "full" for w in weeks):
        return {"available": False, "period": period,
                "reason": "No like-for-like earlier period: activity was not fully recorded then."}
    return {"available": True, "period": period, "kpis": _kpis(rows)}


def assemble(data: dict, weeks: list[dict], previous: dict | None = None, prev_weeks: list[dict] | None = None, *,
             iod: str | None = None, usernames: list[str] | None = None, sort: str = "ratings",
             hours: str = "reported", include_unused: bool = False, hidden_partial: bool = False) -> dict:
    weeks = _with_status(weeks, data)
    everyone = build_rows(data, weeks)
    matching = _select(everyone, iod, usernames)
    shown = [r for r in matching if include_unused or r["ever_active"]]
    rows = sort_rows(shown, sort, hours)
    weeks = [{**w, "totals": _sum_cells(r["weeks"][i] for r in rows) if w["recording"] != "none" else None}
             for i, w in enumerate(weeks)]
    comparison = None
    if previous is not None and prev_weeks:
        prev_weeks = _with_status(prev_weeks, previous)
        comparison = build_comparison(_select(build_rows(previous, prev_weeks), iod, usernames), prev_weeks)
    return {
        "period": {"start": weeks[0]["start"].isoformat(), "end": weeks[-1]["end"].isoformat(),
                   "completed_weeks": sum(w["complete"] for w in weeks), "weeks": len(weeks)},
        "filters": {"iod": iod, "users": usernames or [], "sort": sort, "hours": hours,
                    "include_unused": include_unused},
        "weeks": [{**w, "start": w["start"].isoformat(), "end": w["end"].isoformat()} for w in weeks],
        "users": rows,
        "unused_accounts": sum(not r["ever_active"] for r in matching),
        "kpis": _kpis(rows),
        "comparison": comparison,
        "observations": build_observations(rows, weeks),
        "notes": build_notes(rows, weeks, data, hidden_partial),
        "options": {"iods": sorted({r["iod"] for r in everyone}),
                    "users": [{"username": r["username"], "iod": r["iod"]} for r in everyone]},
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


# ── Database reads ───────────────────────────────────────────────────────────

async def _load_accounts() -> tuple[dict, dict]:
    from iod_registry import resolve_user_iod
    users = {}
    async for u in db.users.find({}, {"_id": 0, "username": 1, "iod": 1, "created_at": 1}):
        users[u["username"]] = {**u, "iod": u.get("iod") or resolve_user_iod(u["username"])}
    first_seen = {}
    for col, field, match in ((user_sessions_col, "login_at", {}),
                              (user_action_log_col, "timestamp", {"action_type": {"$in": list(ACTION_TYPES)}})):
        async for r in col.aggregate([{"$match": match}, {"$group": {"_id": "$username", "first": {"$min": f"${field}"}}}]):
            first_seen[r["_id"]] = min(first_seen.get(r["_id"], r["first"]), r["first"])
    return users, first_seen


async def _load_action_days(lo: str, hi: str) -> dict:
    day = {"$dateToString": {"date": {"$dateFromString": {"dateString": "$timestamp"}},
                             "format": "%Y-%m-%d", "timezone": "Asia/Kolkata"}}
    out = defaultdict(dict)
    async for r in user_action_log_col.aggregate([
        {"$match": {"timestamp": {"$gte": lo, "$lt": hi}, "action_type": {"$in": list(ACTION_TYPES)}}},
        {"$group": {"_id": {"u": "$username", "d": day, "t": "$action_type"}, "n": {"$sum": 1}}},
    ]):
        out[(r["_id"]["u"], r["_id"]["d"])][r["_id"]["t"]] = r["n"]
    return dict(out)


async def _load_repeat_ratings(lo: str, hi: str) -> dict:
    # detail reads "rating=4 on item <id>" with an optional "(updated)".
    item = {"$arrayElemAt": [{"$split": ["$detail", " "]}, 3]}
    return {r["_id"]: r["n"] async for r in user_action_log_col.aggregate([
        {"$match": {"timestamp": {"$gte": lo, "$lt": hi}, "action_type": "relevance_rating"}},
        {"$group": {"_id": {"u": "$username", "i": item}, "n": {"$sum": 1}}},
        {"$group": {"_id": "$_id.u", "n": {"$sum": {"$subtract": ["$n", 1]}}}},
    ])}


async def _load_period(weeks: list[dict], users: dict, first_seen: dict) -> dict:
    lo, hi = ist_day_bounds(weeks[0]["start"].isoformat(), weeks[-1]["end"].isoformat())
    fields = {"_id": 0, "username": 1, "login_at": 1, "logout_at": 1, "last_activity_at": 1,
              "use_tracked": 1, "use_seconds": 1, "automated": 1}
    # Any login overlapping the period, so time running over a week's edge is split correctly.
    sessions = [s async for s in user_sessions_col.find(
        {"login_at": {"$lt": hi}, "last_activity_at": {"$gte": lo}}, fields)]
    first = min(first_seen.values(), default=None)
    return {
        "sessions": sessions, "users": users, "first_seen": first_seen,
        "action_days": await _load_action_days(lo, hi),
        "repeat_ratings": await _load_repeat_ratings(lo, hi),
        "recording_start": datetime.fromisoformat(first).astimezone(IST) if first else None,
    }


async def build_activity_analytics(weeks: list[dict], today: date, *, compare: bool = True, **options) -> dict:
    users, first_seen = await _load_accounts()
    data = await _load_period(weeks, users, first_seen)
    previous, prev_weeks = None, None
    if compare:
        prev_weeks = preceding_weeks(weeks, today)
        previous = await _load_period(prev_weeks, users, first_seen)
    return assemble(data, weeks, previous, prev_weeks, **options)
