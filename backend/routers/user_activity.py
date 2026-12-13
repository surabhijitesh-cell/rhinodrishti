"""
User Activity endpoints (admin-only): Currently Online + date-range Activity
Report (JSON + PDF), backing the User Management > Activity tab, and the weekly
User Activity Analytics (JSON + PDF + CSV).
"""
import io
from datetime import date, datetime
from typing import Annotated, Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response, StreamingResponse
from pydantic import StringConstraints

from utils.auth import require_admin_role
from utils.pdf_render import render_pdf_off_loop
from user_activity import get_online_sessions, build_activity_report, log_action
from activity_analytics import (
    DEFAULT_WEEKS, WEEK_PRESETS, PeriodError, build_activity_analytics, custom_weeks, last_completed_weeks,
)
from activity_analytics_export import render_csv, render_pdf
from brief_periods import IST
from shared import logger

router = APIRouter()


@router.get("/admin/user-activity/online")
async def currently_online(admin: dict = Depends(require_admin_role)):
    sessions = await get_online_sessions()
    return {"sessions": sessions, "count": len(sessions)}


def _check_dates(date_from: str, date_to: str) -> None:
    try:
        ordered = date.fromisoformat(date_from) <= date.fromisoformat(date_to)
    except ValueError:
        raise HTTPException(status_code=400, detail="Dates must look like 2026-09-01")
    if not ordered:
        raise HTTPException(status_code=400, detail="date_from must not be after date_to")


@router.get("/admin/user-activity/report")
async def activity_report(
    date_from: str = Query(..., description="ISO date, e.g. 2026-09-01"),
    date_to: str = Query(..., description="ISO date, e.g. 2026-09-07"),
    admin: dict = Depends(require_admin_role),
):
    _check_dates(date_from, date_to)
    return await build_activity_report(date_from, date_to)


def _ascii(s) -> str:
    """fpdf2 default fonts are Latin-1 — strip non-encodable chars."""
    if not s:
        return ""
    if not isinstance(s, str):
        s = str(s)
    return s.encode("latin-1", errors="replace").decode("latin-1")


# ── Palette — identical to brief_monthly.py ──────────────────────────────────
C_BG       = (30,  35,  25)
C_ACCENT   = (180, 220, 80)
C_SEC_BG   = (230, 240, 220)
C_SEC_TEXT = (50,  60,  40)
C_TBL_HDR  = (45,  65,  40)
C_TBL_ALT  = (245, 248, 242)


def _new_pdf(report: dict, subtitle: str):
    """Same visual identity as the Daily/Monthly/Fortnightly briefs (dark
    header/footer bar, lime accent, cream section bands, bordered tables) —
    see brief_monthly.py's _render_pdf for the reference implementation this
    mirrors. Returns (pdf, NL) ready for a caller to add content to."""
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos

    NL = {"new_x": XPos.LMARGIN, "new_y": YPos.NEXT}

    date_from, date_to = report["date_from"], report["date_to"]
    period_label = f"{date_from} to {date_to}"
    gen_ts = report.get("generated_at", "")[:19].replace("T", " ")

    class ActivityPDF(FPDF):
        def header(self):
            self.set_fill_color(*C_BG)
            self.rect(0, 0, 210, 28, "F")
            self.set_font("Helvetica", "B", 16)
            self.set_text_color(*C_ACCENT)
            self.set_y(4)
            self.cell(0, 8, "RHINO DRISHTI", align="C", new_x="LMARGIN", new_y="NEXT")
            self.set_font("Helvetica", "", 8)
            self.set_text_color(160, 170, 150)
            self.cell(0, 4, f"NER INTELLIGENCE PLATFORM  |  {subtitle}", align="C", new_x="LMARGIN", new_y="NEXT")
            self.set_font("Helvetica", "", 7)
            self.cell(0, 4, _ascii(f"Classification: RESTRICTED  |  Period: {period_label}  |  Generated: {gen_ts} UTC"), align="C", new_x="LMARGIN", new_y="NEXT")
            self.set_y(32)

        def footer(self):
            self.set_y(-12)
            self.set_fill_color(*C_BG)
            self.rect(0, self.h - 12, 210, 12, "F")
            self.set_font("Helvetica", "I", 7)
            self.set_text_color(*C_ACCENT)
            self.cell(0, 10, _ascii(f"Rhino Drishti User Activity Report | {period_label} | Page {self.page_no()}/{{nb}} | RESTRICTED"), align="C")

        def section_title(self, title):
            self.set_font("Helvetica", "B", 12)
            self.set_text_color(*C_SEC_TEXT)
            self.set_fill_color(*C_SEC_BG)
            self.cell(0, 8, _ascii(f"  {title}"), fill=True, **NL)
            self.ln(2)

    pdf = ActivityPDF()
    pdf.alias_nb_pages()
    pdf.set_margins(10, 10, 10)
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()
    return pdf, NL


def _draw_summary_table(pdf, NL, users):
    headers = ["Username", "IOD", "Logins", "Active (min)", "Ratings", "Uploads", "Training"]
    col_ws = [40, 25, 20, 25, 25, 25, 25]
    pdf.set_fill_color(*C_TBL_HDR)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 7)
    for j, (h, w) in enumerate(zip(headers, col_ws)):
        kw = NL if j == len(headers) - 1 else {}
        pdf.cell(w, 6, h, fill=True, border=1, **kw)
    for i, u in enumerate(users):
        if pdf.get_y() > 265:
            pdf.add_page()
        row = [
            u["username"], u["iod"], u["login_count"], u["total_active_minutes"],
            u["relevance_ratings_given"], u["manual_uploads"], u["training_actions"],
        ]
        pdf.set_fill_color(*C_TBL_ALT if i % 2 == 0 else (255, 255, 255))
        pdf.set_text_color(40, 40, 40)
        pdf.set_font("Helvetica", "", 7)
        for j, (v, w) in enumerate(zip(row, col_ws)):
            kw = NL if j == len(row) - 1 else {}
            pdf.cell(w, 5.5, _ascii(str(v)), fill=True, border=1, **kw)


def _draw_session_table(pdf, NL, sessions):
    headers = ["Login", "Logout", "Duration (min)", "IP Address"]
    col_ws = [50, 50, 30, 50]
    pdf.set_fill_color(*C_TBL_HDR)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 7)
    for j, (h, w) in enumerate(zip(headers, col_ws)):
        kw = NL if j == len(headers) - 1 else {}
        pdf.cell(w, 6, h, fill=True, border=1, **kw)
    for i, s in enumerate(sessions):
        if pdf.get_y() > 265:
            pdf.add_page()
        logout_display = s["logout_at"][:19].replace("T", " ") if s["logout_at"] else "still active"
        row = [
            (s["login_at"] or "")[:19].replace("T", " "),
            logout_display,
            s["duration_minutes"],
            s["ip_address"],
        ]
        pdf.set_fill_color(*C_TBL_ALT if i % 2 == 0 else (255, 255, 255))
        pdf.set_text_color(40, 40, 40)
        pdf.set_font("Helvetica", "", 7)
        for j, (v, w) in enumerate(zip(row, col_ws)):
            kw = NL if j == len(row) - 1 else {}
            pdf.cell(w, 5.5, _ascii(str(v)), fill=True, border=1, **kw)


def _render_summary_pdf(report: dict) -> bytes:
    """Usage summary only — one row per user. This is the main report PDF."""
    pdf, NL = _new_pdf(report, "USER ACTIVITY SUMMARY")
    if not report["users"]:
        pdf.section_title("No user activity recorded in this period")
        return bytes(pdf.output())
    pdf.section_title(f"USAGE SUMMARY ({len(report['users'])} users)")
    _draw_summary_table(pdf, NL, report["users"])
    return bytes(pdf.output())


def _render_detail_pdf(report: dict) -> bytes:
    """Per-user login session log — generated separately, only when needed."""
    pdf, NL = _new_pdf(report, "USER ACTIVITY DETAIL LOG")
    if not report["users"]:
        pdf.section_title("No user activity recorded in this period")
        return bytes(pdf.output())

    for u in report["users"]:
        if pdf.get_y() > 240:
            pdf.add_page()
        pdf.section_title(f"{u['username']}  ({u['iod']})")

        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(*C_SEC_TEXT)
        pdf.cell(0, 6, _ascii(
            f"Logins: {u['login_count']}   "
            f"Total Active: {u['total_active_minutes']} min   "
            f"Relevance ratings: {u['relevance_ratings_given']}   "
            f"Manual uploads: {u['manual_uploads']}   "
            f"Training actions: {u['training_actions']}"
        ), **NL)
        pdf.ln(1)

        if u["sessions"]:
            _draw_session_table(pdf, NL, u["sessions"])
        pdf.ln(4)

    return bytes(pdf.output())


@router.get("/admin/user-activity/report/pdf")
async def activity_report_pdf(
    date_from: str = Query(...),
    date_to: str = Query(...),
    admin: dict = Depends(require_admin_role),
):
    _check_dates(date_from, date_to)
    report = await build_activity_report(date_from, date_to)
    try:
        pdf_bytes = _render_summary_pdf(report)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF render error: {type(e).__name__}: {e}")
    filename = f"user_activity_summary_{date_from}_to_{date_to}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes), media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/admin/user-activity/report/pdf/detail")
async def activity_report_pdf_detail(
    date_from: str = Query(...),
    date_to: str = Query(...),
    admin: dict = Depends(require_admin_role),
):
    _check_dates(date_from, date_to)
    report = await build_activity_report(date_from, date_to)
    try:
        pdf_bytes = _render_detail_pdf(report)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF render error: {type(e).__name__}: {e}")
    filename = f"user_activity_detail_{date_from}_to_{date_to}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes), media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ── User Activity Analytics ──────────────────────────────────────────────────

class AnalyticsQuery:
    """The analytics control bar, shared by the screen, the PDF and the CSV."""

    def __init__(
        self,
        weeks: int = Query(DEFAULT_WEEKS, description="Last N completed weeks"),
        date_from: Optional[date] = Query(None, description="Custom range start (IST day)"),
        date_to: Optional[date] = Query(None, description="Custom range end (IST day)"),
        include_partial: bool = Query(False),
        iod: Optional[str] = Query(None, max_length=40),
        users: list[Annotated[str, StringConstraints(max_length=64)]] = Query([], max_length=200),
        sort: Literal["ratings", "logins", "hours", "username"] = Query("ratings"),
        hours: Literal["reported", "corrected"] = Query("reported"),
        include_unused: bool = Query(False),
        compare: bool = Query(True),
    ):
        self.today = datetime.now(IST).date()
        custom = date_from is not None or date_to is not None
        try:
            if custom and not (date_from and date_to):
                raise PeriodError("Choose both a start and an end date.")
            if not custom and weeks not in WEEK_PRESETS:
                raise PeriodError(f"Choose the last {', '.join(map(str, WEEK_PRESETS))} weeks or a custom range.")
            self.weeks = (custom_weeks(date_from, date_to, self.today, include_partial) if custom
                          else last_completed_weeks(weeks, self.today))
        except PeriodError as e:
            raise HTTPException(status_code=400, detail=str(e))
        hidden_partial = custom and (self.weeks[0]["start"], self.weeks[-1]["end"]) != (date_from, date_to)
        self.options = {"iod": iod or None, "usernames": users or None, "sort": sort, "hours": hours,
                        "include_unused": include_unused, "hidden_partial": hidden_partial, "compare": compare}

    async def build(self) -> dict:
        return await build_activity_analytics(self.weeks, self.today, **self.options)


def _attachment(content, media_type: str, payload: dict, ext: str) -> Response:
    p = payload["period"]
    name = f"user_activity_analytics_{p['start']}_to_{p['end']}.{ext}"
    return Response(content, media_type=media_type, headers={"Content-Disposition": f'attachment; filename="{name}"'})


async def _audit_export(admin: dict, kind: str, payload: dict) -> None:
    p, f = payload["period"], payload["filters"]
    await log_action(admin, "analytics_export",
                     f"{kind} {p['start']} to {p['end']}; iod={f['iod'] or 'all'}; users={','.join(f['users']) or 'all'}")


@router.get("/admin/user-activity/analytics")
async def activity_analytics(admin: dict = Depends(require_admin_role), query: AnalyticsQuery = Depends()):
    return await query.build()


@router.get("/admin/user-activity/analytics/pdf")
async def activity_analytics_pdf(
    metric: Literal["logins", "ratings", "hours", "uploads", "training"] = Query("logins"),
    admin: dict = Depends(require_admin_role),
    query: AnalyticsQuery = Depends(),
):
    payload = await query.build()
    try:
        content = await render_pdf_off_loop(render_pdf, payload, metric)
    except Exception:
        logger.exception("Analytics PDF failed")
        raise HTTPException(status_code=500, detail="The PDF could not be created. Please try again.")
    await _audit_export(admin, "PDF", payload)
    return _attachment(content, "application/pdf", payload, "pdf")


@router.get("/admin/user-activity/analytics/csv")
async def activity_analytics_csv(admin: dict = Depends(require_admin_role), query: AnalyticsQuery = Depends()):
    payload = await query.build()
    await _audit_export(admin, "CSV", payload)
    return _attachment(render_csv(payload), "text/csv; charset=utf-8", payload, "csv")
