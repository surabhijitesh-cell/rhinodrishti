"""
test_activity_analytics_v53.py: weekly User Activity Analytics: week grouping in
IST, overlap handling, missing vs zero, filters, and screen/CSV/PDF agreement.

Pure-function tests on made-up records: no Mongo, network or LLM calls.

Run:  cd backend && python -m pytest tests/test_activity_analytics_v53.py -v
"""
import asyncio
import csv
import io
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import fitz
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent.parent))

import activity_analytics as aa
import activity_analytics_export as ex
import user_activity as ua
from brief_periods import IST
from routers import user_activity as route
from utils.auth import get_current_user

TODAY = date(2026, 12, 16)  # a Wednesday
W1, W2 = date(2026, 11, 30), date(2026, 12, 7)  # two Mondays


def _at(day, hour=0, minute=0):
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST).astimezone(timezone.utc).isoformat()


def _session(user, start, end, **extra):
    return {"username": user, "login_at": start, "last_activity_at": end, "logout_at": None, **extra}


def _data(sessions=(), actions=None, users=None, repeats=None, recording=None):
    users = users or {"ann": "IOD-1", "bob": "IOD-4"}
    docs = {u: {"username": u, "iod": iod, "created_at": "2026-01-01T00:00:00+00:00"} for u, iod in users.items()}
    first = {}
    for s in sessions:
        first[s["username"]] = min(first.get(s["username"], "~"), s["login_at"])
    for (u, day) in (actions or {}):
        first[u] = min(first.get(u, "~"), _at(date.fromisoformat(day), 12))
    return {"sessions": list(sessions), "users": docs, "first_seen": first, "action_days": actions or {},
            "repeat_ratings": repeats or {}, "recording_start": recording or datetime(2026, 1, 1, tzinfo=IST)}


def _two_weeks():
    return aa.last_completed_weeks(2, TODAY)


def _sample(**kw):
    sessions = [
        _session("ann", _at(W1, 9), _at(W1, 11)),
        _session("ann", _at(W1, 10), _at(W1, 12)),          # overlaps the first by an hour
        _session("bob", _at(W2, 9), _at(W2, 9, 30)),
    ]
    actions = {("ann", "2026-12-01"): {"relevance_rating": 8, "manual_upload": 1},
               ("bob", "2026-12-13"): {"relevance_rating": 2, "training_action": 3}}
    return aa.assemble(_data(sessions, actions), _two_weeks(), **kw)


def _user(payload, name):
    return next(u for u in payload["users"] if u["username"] == name)


# -- weeks --------------------------------------------------------------------

def test_presets_are_consecutive_complete_monday_weeks():
    weeks = aa.last_completed_weeks(8, TODAY)
    assert len(weeks) == 8 and all(w["complete"] and w["start"].weekday() == 0 for w in weeks)
    assert weeks[-1]["end"] == date(2026, 12, 13)
    assert all(b["start"] - a["end"] == timedelta(days=1) for a, b in zip(weeks, weeks[1:]))


@pytest.mark.parametrize("today,last_end", [(date(2026, 12, 13), date(2026, 12, 6)), (date(2026, 12, 14), date(2026, 12, 13))])
def test_week_completes_only_after_its_sunday(today, last_end):
    assert aa.last_completed_weeks(1, today)[0]["end"] == last_end


def test_custom_range_drops_or_marks_partial_weeks():
    start, end = date(2026, 12, 2), date(2026, 12, 16)
    assert [w["start"] for w in aa.custom_weeks(start, end, TODAY, False)] == [W2]
    kept = aa.custom_weeks(start, end, TODAY, True)
    assert [w["complete"] for w in kept] == [False, True, False]
    assert (kept[0]["start"], kept[-1]["end"]) == (start, end)


@pytest.mark.parametrize("start,end", [
    (date(2026, 12, 9), date(2026, 12, 8)), (date(2026, 12, 9), date(2026, 12, 17)),
    (date(2025, 1, 1), date(2026, 12, 1)), (date(2026, 12, 8), date(2026, 12, 9)),
])
def test_unusable_ranges_are_refused(start, end):
    with pytest.raises(aa.PeriodError):
        aa.custom_weeks(start, end, TODAY, False)


def test_preceding_period_is_the_same_length_and_does_not_overlap():
    weeks = aa.custom_weeks(date(2026, 12, 2), date(2026, 12, 16), TODAY, True)
    before = aa.preceding_weeks(weeks, TODAY)
    assert [w["end"] - w["start"] for w in before] == [w["end"] - w["start"] for w in weeks]
    assert before[-1]["end"] < weeks[0]["start"]


def test_sunday_night_ist_belongs_to_the_week_that_is_ending():
    late, early = _at(date(2026, 12, 6), 23, 59), _at(W2, 0, 0)
    payload = aa.assemble(_data([_session("ann", late, late), _session("ann", early, early)]), _two_weeks())
    assert [c["logins"] for c in _user(payload, "ann")["weeks"]] == [1, 1]


# -- active time --------------------------------------------------------------

def test_overlapping_logins_add_up_in_reported_but_count_once_in_corrected():
    cell = _user(_sample(), "ann")["weeks"][0]
    assert (cell["reported_minutes"], cell["corrected_minutes"]) == (240.0, 180.0)
    assert cell["flags"] == ["overlap"]


def test_time_over_the_week_edge_is_split_only_in_corrected():
    s = _session("ann", _at(date(2026, 12, 6), 22), _at(W2, 3))
    cells = _user(aa.assemble(_data([s]), _two_weeks()), "ann")["weeks"]
    assert [c["reported_minutes"] for c in cells] == [300.0, 0]
    assert [c["corrected_minutes"] for c in cells] == [120.0, 180.0]


def test_impossible_week_is_flagged_and_never_capped():
    sessions = [_session("ann", _at(W1 + timedelta(days=d)), _at(W1 + timedelta(days=d + 1))) for d in range(7)] * 2
    payload = aa.assemble(_data(sessions), _two_weeks())
    cell = _user(payload, "ann")["weeks"][0]
    assert cell["reported_minutes"] == 2 * 168 * 60 and cell["corrected_minutes"] == 168 * 60
    assert "over_limit" in cell["flags"]
    assert any("Measurement anomaly" in o for o in payload["observations"])


def test_measured_use_replaces_open_tab_time():
    s = _session("ann", _at(W1, 0), _at(W1, 20), use_tracked=True,
                 use_seconds={"2026-11-30": 1800, "2026-12-07": 600})
    assert aa.corrected_minutes([s], W1, W1 + timedelta(days=6)) == 30.0
    assert aa.corrected_minutes([s], W2, W2 + timedelta(days=6)) == 10.0


# -- missing vs zero ----------------------------------------------------------

def test_unused_account_is_zero_and_unborn_account_is_missing():
    data = _data([_session("ann", _at(W1, 9), _at(W1, 10)), _session("ann", _at(W2, 9), _at(W2, 10))])
    data["users"]["bob"]["created_at"] = _at(W2, 5)
    payload = aa.assemble(data, _two_weeks(), include_unused=True)
    missing, zero = _user(payload, "bob")["weeks"]
    assert missing is None and zero["logins"] == 0


def test_week_without_any_record_is_missing_for_everyone():
    payload = aa.assemble(_data([_session("ann", _at(W1, 9), _at(W1, 10))]), _two_weeks())
    assert payload["weeks"][1]["recording"] == "none" and payload["weeks"][1]["totals"] is None
    assert all(u["weeks"][1] is None for u in payload["users"])
    assert any("missing, not zero" in n for n in payload["notes"])


def test_first_week_of_recording_is_marked_partial():
    data = _data([_session("ann", _at(W1 + timedelta(days=1)), _at(W1 + timedelta(days=1), 1))],
                 recording=datetime(2026, 12, 1, tzinfo=IST))
    assert aa.assemble(data, _two_weeks())["weeks"][0]["recording"] == "partial"


def test_removed_account_keeps_its_history():
    payload = aa.assemble(_data([_session("gone", _at(W1, 9), _at(W1, 10)), _session("ann", _at(W2, 9), _at(W2, 10))]),
                          _two_weeks())
    cells = _user(payload, "gone")["weeks"]
    assert cells[0]["logins"] == 1 and cells[1] is None


def test_empty_data_gives_an_empty_payload_and_still_exports():
    data = {**_data(), "recording_start": None}
    payload = aa.assemble(data, _two_weeks())
    assert payload["users"] == [] and payload["kpis"]["logins"] == 0 and payload["observations"] == []
    assert ex.render_pdf(payload).startswith(b"%PDF")
    assert len(ex.render_csv(payload).splitlines()) == 1


# -- filters, sorting, colours, comparison ------------------------------------

def test_iod_and_user_filters_change_rows_and_totals():
    assert [u["username"] for u in _sample(iod="IOD-4")["users"]] == ["bob"]
    assert _sample(iod="IOD-4")["kpis"]["ratings"] == 2
    assert _sample(usernames=["ann"])["kpis"]["ratings"] == 8
    assert len(_sample(iod="IOD-4")["options"]["users"]) == 2


def test_sorting_and_stable_colours():
    by_ratings, by_name = _sample(sort="ratings"), _sample(sort="username", iod="IOD-4")
    assert [u["username"] for u in by_ratings["users"]] == ["ann", "bob"]
    assert _user(by_ratings, "bob")["colour"] == _user(by_name, "bob")["colour"]
    assert _user(by_ratings, "ann")["colour"] != _user(by_ratings, "bob")["colour"]


def test_totals_agree_across_weeks_users_and_kpis():
    p = _sample()
    for f in aa.COUNT_FIELDS:
        assert p["kpis"][f] == sum(u["totals"][f] for u in p["users"]) == sum(w["totals"][f] for w in p["weeks"])
    assert p["kpis"]["active_users"] == 2


def test_comparison_needs_a_fully_recorded_earlier_period():
    weeks = _two_weeks()
    before = aa.preceding_weeks(weeks, TODAY)
    old = [_session("ann", _at(w["start"], 9), _at(w["start"], 10)) for w in before]
    good = aa.assemble(_data(old), weeks, _data(old), before)["comparison"]
    assert good["available"] and good["kpis"]["logins"] == 2
    none = aa.assemble(_data(old), weeks, _data(old[:1]), before)["comparison"]
    assert not none["available"]


def test_observations_are_computed_from_the_records():
    text = " ".join(_sample()["observations"])
    assert "fell 75.0%" in text and "ann recorded 80.0% of all ratings (8 of 10)" in text


# -- the weekly report uses the same rules ------------------------------------

class _Cursor:
    def __init__(self, rows):
        self.rows = rows

    def sort(self, *_):
        return self

    async def __aiter__(self):
        for r in self.rows:
            yield r


class _Col:
    def __init__(self, rows, field=None):
        self.rows, self.field = rows, field

    def find(self, query=None, *_):
        if not self.field:
            return _Cursor(self.rows)
        bounds = query[self.field]
        types = query.get("action_type", {}).get("$in")
        return _Cursor([r for r in self.rows if bounds["$gte"] <= r[self.field] < bounds["$lt"]
                        and (types is None or r["action_type"] in types)])


def test_weekly_report_and_analytics_give_the_same_figures(monkeypatch):
    sessions = [_session("ann", _at(W2, 0, 5), _at(W2, 2)), _session("ann", _at(W2, 1), _at(W2, 3)),
                _session("ann", _at(date(2026, 12, 13), 23, 50), _at(date(2026, 12, 14), 1))]
    log = [{"username": "ann", "action_type": t, "timestamp": _at(W2, 5), "detail": ""}
           for t in ("relevance_rating", "relevance_rating", "analytics_export")]
    log.append({"username": "boss", "action_type": "analytics_export", "timestamp": _at(W2, 5), "detail": ""})
    monkeypatch.setattr(ua, "user_sessions_col", _Col(sessions, "login_at"))
    monkeypatch.setattr(ua, "user_action_log_col", _Col(log, "timestamp"))
    monkeypatch.setattr(ua, "db", type("D", (), {"users": _Col([{"username": "ann", "iod": "IOD-1"}])}))
    report = asyncio.run(ua.build_activity_report("2026-12-07", "2026-12-13"))["users"]
    assert [u["username"] for u in report] == ["ann"], "an export must not appear as user activity"

    payload = aa.assemble(_data(sessions, {("ann", "2026-12-07"): {"relevance_rating": 2}}), [_two_weeks()[1]])
    cell = _user(payload, "ann")["weeks"][0]
    assert (cell["logins"], cell["reported_minutes"], cell["ratings"]) == (
        report[0]["login_count"], report[0]["total_active_minutes"], report[0]["relevance_ratings_given"])
    assert cell["logins"] == 3


# -- exports ------------------------------------------------------------------

def test_csv_matches_the_payload_row_for_row():
    payload = _sample()
    rows = list(csv.DictReader(io.StringIO(ex.render_csv(payload).lstrip("﻿"))))
    assert len(rows) == 4 and rows[0]["week_start"] == "2026-11-30"
    ann = next(r for r in rows if r["username"] == "ann")
    assert (ann["active_minutes"], ann["active_hours"], ann["ratings"]) == ("240.0", "4.0", "8")
    assert "overlapping" in ann["data_quality_flag"]
    assert sum(int(r["logins"]) for r in rows) == payload["kpis"]["logins"]


def test_csv_leaves_missing_weeks_blank_and_defuses_formulas():
    data = _data([_session("=cmd", _at(W1, 9), _at(W1, 10))], users={"=cmd": "IOD-1"})
    rows = list(csv.DictReader(io.StringIO(ex.render_csv(aa.assemble(data, _two_weeks())).lstrip("﻿"))))
    assert rows[0]["username"] == "'=cmd"
    assert rows[1]["logins"] == "" and rows[1]["data_quality_flag"].startswith("No data")


def test_pdf_is_one_a3_landscape_page_with_the_same_totals():
    payload = _sample()
    doc = fitz.open(stream=ex.render_pdf(payload, "ratings"), filetype="pdf")
    assert doc.page_count == 1
    assert [round(v / 72 * 25.4) for v in (doc[0].rect.width, doc[0].rect.height)] == [420, 297]
    text = doc[0].get_text()
    for expected in ("RHINO DRISHTI", "RESTRICTED", "30 Nov 2026 - 13 Dec 2026", "ann", "bob", "DATA QUALITY NOTES"):
        assert expected in text
    assert not doc[0].get_images()


@pytest.mark.parametrize("users,weeks", [(60, 8), (20, 26), (3, 53)])
def test_pdf_spreads_over_pages_without_running_off_them(users, weeks):
    names = {f"user_with_a_long_name_{i}": "IOD-CIJ" for i in range(users)}
    period = aa.last_completed_weeks(weeks, TODAY)
    sessions = [_session(n, _at(w["start"], 9), _at(w["start"], 10)) for n in names for w in period]
    data = _data(sessions, users=names, recording=datetime(2025, 1, 1, tzinfo=IST))
    doc = fitz.open(stream=ex.render_pdf(aa.assemble(data, period)), filetype="pdf")
    assert doc.page_count > 1
    for page in doc:
        blocks = [b for b in page.get_text("words") if not b[4].isspace()]
        assert max(b[2] for b in blocks) <= page.rect.width and max(b[3] for b in blocks) <= page.rect.height


# -- access, validation, real use ---------------------------------------------

@pytest.fixture
def client(monkeypatch):
    app = FastAPI()
    app.include_router(route.router)
    logged = []

    async def fake_build(weeks, today, *, compare=True, **options):
        data = _data([_session("ann", _at(weeks[-1]["start"], 9), _at(weeks[-1]["start"], 10))])
        return aa.assemble(data, weeks, **options)

    async def fake_log(user, action, detail):
        logged.append((user["username"], action, detail))

    monkeypatch.setattr(route, "build_activity_analytics", fake_build)
    monkeypatch.setattr(route, "log_action", fake_log)
    app.dependency_overrides[get_current_user] = lambda: {"id": "1", "username": "boss", "role": "admin"}
    c = TestClient(app)
    c.logged, c.app_ref = logged, app
    return c


PATHS = ["/admin/user-activity/analytics", "/admin/user-activity/analytics/pdf", "/admin/user-activity/analytics/csv"]


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("role", ["analyst", "viewer"])
def test_only_admins_may_open_or_export(client, path, role):
    client.app_ref.dependency_overrides[get_current_user] = lambda: {"id": "2", "username": "x", "role": role}
    assert client.get(path).status_code == 403
    assert client.logged == []


def test_login_is_required(client):
    client.app_ref.dependency_overrides.clear()
    assert client.get(PATHS[0]).status_code == 401


@pytest.mark.parametrize("query", ["weeks=5", "date_from=2026-09-07", "date_from=2026-09-20&date_to=2026-09-07"])
def test_bad_periods_get_a_plain_message(client, query):
    res = client.get(f"{PATHS[0]}?{query}")
    assert res.status_code == 400 and res.json()["detail"]


def test_exports_are_named_and_audited(client):
    pdf, csv_res = client.get(PATHS[1] + "?weeks=4&metric=hours"), client.get(PATHS[2] + "?weeks=4")
    assert pdf.content.startswith(b"%PDF") and csv_res.text.lstrip("﻿").startswith("week_start")
    assert ".pdf" in pdf.headers["content-disposition"]
    assert [(u, a, d[:3]) for u, a, d in client.logged] == [("boss", "analytics_export", "PDF"), ("boss", "analytics_export", "CSV")]


def test_weekly_report_refuses_broken_dates(client):
    assert client.get("/admin/user-activity/report?date_from=abc&date_to=2026-09-07").status_code == 400


@pytest.mark.parametrize("agent,expected", [
    ("curl/8.5.0", True), ("python-requests/2.32", True), ("", True),
    ("Mozilla/5.0 (Windows NT 10.0) Chrome/142", False),
])
def test_scripts_are_told_apart_from_browsers(agent, expected):
    assert ua.is_automated_agent(agent) is expected


def test_real_use_is_added_only_when_the_browser_reports_it():
    now = datetime(2026, 12, 13, 20, 0, tzinfo=timezone.utc)  # already 14 Dec in IST
    idle = ua._real_use_update(now, False)[0]["$set"]
    used = ua._real_use_update(now, True)[0]["$set"]
    assert idle == {"last_activity_at": now.isoformat(), "use_tracked": True}
    assert "use_seconds.2026-12-14" in used and "last_use_ms" in used


def test_ratings_chart_stays_readable_with_many_raters_and_a_year_of_weeks():
    names = {f"user_{n:02d}": "IOD-1" for n in range(60)}
    actions = {(u, (TODAY - timedelta(days=10)).isoformat()): {"relevance_rating": n + 1} for n, u in enumerate(names)}
    for weeks in (_two_weeks(), aa.custom_weeks(TODAY - timedelta(weeks=53), TODAY, TODAY, False)):
        payload = aa.assemble(_data(users=names, actions=actions), weeks)
        assert payload["kpis"]["ratings"] == 1830
        text = fitz.open(stream=ex.render_pdf(payload), filetype="pdf")[0].get_text()
        assert "48 more, colours as in the user table" in text


def test_one_dominant_account_is_reported_once():
    actions = {("ann", W2.isoformat()): {"relevance_rating": 95}, ("bob", W2.isoformat()): {"relevance_rating": 5}}
    lines = [o for o in aa.assemble(_data(actions=actions), _two_weeks())["observations"] if "of all ratings" in o]
    assert lines == ["ann recorded 95.0% of all ratings (95 of 100)."]
