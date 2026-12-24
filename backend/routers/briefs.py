"""Daily Brief generation, PDF export, custom briefs, weekly trends."""
from fastapi import APIRouter, Query, HTTPException, BackgroundTasks, Depends
from utils.roles import require_analyst_or_admin
from fastapi.responses import StreamingResponse
from typing import Optional
from datetime import datetime, timezone, timedelta
import io
import os
import re
import uuid
from brief_periods import IST, ist_today
from utils.pdf_render import render_pdf_off_loop
from shared import (
    db, intelligence_col, briefs_col, uploads_col, patterns_col,
    DailyBrief, logger, NER_STATES,
    has_non_latin_chars, translate_to_english,
)

router = APIRouter()


# ============================================================
# Faultline tag enrichment (PAOI overlay for Daily Brief)
# ============================================================
async def attach_faultline_tags(items: list[dict]) -> None:
    """
    Enrich brief news items in-place with `faultline_tags`:
      [{id, name, score, is_priority}]
    Each tag = a faultline this article was mapped to (via faultline_mappings),
    with is_priority=True if that faultline belongs to any PAOI.

    is_priority drives the RED chip in the Daily Brief UI. Best (highest-impact)
    faultline per article is listed first. Only confident mappings count
    (confidence >= 45, matching the scoring significance gate).

    Cheap: one mappings query + one faultlines lookup for the whole batch.
    No-op if the faultline collections aren't seeded yet (graceful).
    """
    article_ids = [it.get("id") for it in items if it.get("id")]
    if not article_ids:
        return

    try:
        # All mappings for these articles that passed the engine's noise gate (confidence >= 25).
        # Keyword-matched incremental mappings store confidence=30 and are valid signals;
        # the previous threshold of 45 excluded them all.
        cursor = db.faultline_mappings.find(
            {"article_id": {"$in": article_ids}, "confidence": {"$gte": 25}},
            {"_id": 0, "article_id": 1, "faultline_id": 1, "impact_score": 1},
        )
        mappings = [m async for m in cursor]
        if not mappings:
            return

        # Faultline id -> {name, is_priority}
        fl_ids = list({m["faultline_id"] for m in mappings})
        fl_docs = await db.faultlines.find(
            {"id": {"$in": fl_ids}},
            {"_id": 0, "id": 1, "name": 1, "priority_area_ids": 1},
        ).to_list(length=500)
        fl_meta = {
            d["id"]: {
                "name": d.get("name", d["id"]),
                "is_priority": bool(d.get("priority_area_ids")),
            }
            for d in fl_docs
        }

        # Build per-article tag lists (dedup faultline, keep best impact)
        by_article: dict[str, dict[str, dict]] = {}
        for m in mappings:
            aid = m["article_id"]
            fid = m["faultline_id"]
            meta = fl_meta.get(fid)
            if not meta:
                continue
            slot = by_article.setdefault(aid, {})
            existing = slot.get(fid)
            impact = m.get("impact_score", 0)
            if existing is None or impact > existing["score"]:
                slot[fid] = {
                    "id": fid,
                    "name": meta["name"],
                    "score": impact,
                    "is_priority": meta["is_priority"],
                }

        for it in items:
            aid = it.get("id")
            tags = list(by_article.get(aid, {}).values())
            # Priority tags first, then by impact desc
            tags.sort(key=lambda t: (not t["is_priority"], -t["score"]))
            if tags:
                it["faultline_tags"] = tags
    except Exception as e:
        logger.warning(f"attach_faultline_tags failed (non-fatal): {e}")


# ============================================================
# Brief Endpoints
# ============================================================

def _check_date(date: str) -> str:
    """Reject anything that is not a real YYYY-MM-DD day (422)."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date or ""):
        raise HTTPException(status_code=422, detail="date must be YYYY-MM-DD")
    try:
        datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=422, detail="date must be YYYY-MM-DD")
    return date


async def _load_stored_brief(date: Optional[str]) -> dict:
    """Stored brief for `date`, or the newest one when no date. Never generates."""
    if date:
        brief = await briefs_col.find_one({"date": _check_date(date)}, {"_id": 0})
    else:
        brief = await briefs_col.find_one({}, {"_id": 0}, sort=[("date", -1)])
    if not brief:
        raise HTTPException(status_code=404, detail="No brief for this date")
    return brief


@router.get("/daily-brief")
async def get_daily_brief(date: Optional[str] = None):
    return await _load_stored_brief(date)


@router.get("/daily-brief/list")
async def list_daily_briefs(limit: int = Query(60, ge=1, le=366)):
    rows = await briefs_col.find(
        {}, {"_id": 0, "date": 1, "generated_at": 1, "window_start": 1, "window_end": 1}
    ).sort("date", -1).limit(limit).to_list(limit)
    return [{k: v for k, v in r.items() if v is not None} for r in rows]


@router.post("/generate-brief", dependencies=[Depends(require_analyst_or_admin)])
async def generate_brief(background_tasks: BackgroundTasks, date: Optional[str] = None):
    today = ist_today()
    date = _check_date(date) if date else today
    if date > today:
        raise HTTPException(status_code=400, detail="Cannot generate a brief for a future date")
    background_tasks.add_task(generate_brief_for_date, date)
    return {"message": "Brief generation started", "date": date}


def _brief_day_window(brief: dict, date: str) -> tuple:
    """The 24 hours a Daily Brief's header numbers cover: up to the moment the
    brief was generated (or the end of its date for old briefs without one)."""
    if brief.get("window_start") and brief.get("window_end"):
        return brief["window_start"], brief["window_end"]
    try:
        end = datetime.fromisoformat(brief.get("generated_at") or "")
    except ValueError:
        end = datetime.fromisoformat(f"{date}T23:59:59+00:00")
    if end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)
    return (end - timedelta(hours=24)).isoformat(), end.isoformat()


async def _brief_day_counts(brief: dict, date: str) -> tuple:
    """(items, critical, high) published in the brief's 24 hours, counting only
    what the feed shows (rejected and unprocessed items excluded)."""
    start, end = _brief_day_window(brief, date)
    base = {
        "processed": True,
        "published_at": {"$gte": start, "$lte": end},
        "tags": {"$nin": ["not_relevant", "unprocessed", "stage0_filtered", "stage05_filtered", "stage1_filtered"]},
    }
    total = await intelligence_col.count_documents({**base, "severity": {"$ne": "filtered_out"}})
    critical = await intelligence_col.count_documents({**base, "severity": "critical"})
    high = await intelligence_col.count_documents({**base, "severity": "high"})
    return total, critical, high


@router.get("/daily-brief/pdf")
async def get_daily_brief_pdf(date: Optional[str] = None):
    brief = await _load_stored_brief(date)
    date = brief.get("date") or date

    # Re-attach faultline tags so the PDF always reflects current mappings,
    # even when the stored brief predates faultline mapping data.
    for section in ("key_developments", "national_news", "international_news",
                    "cross_border_bangladesh", "cross_border_myanmar"):
        items = brief.get(section) or []
        if items:
            await attach_faultline_tags(items)

    # NOTE: translation removed — translate_brief_for_pdf made N sequential
    # external API calls (one per non-Latin field) causing 40-60s response times
    # that exceeded Render's load-balancer timeout → connection drop → "Network Error".
    # clean_for_pdf() already handles non-Latin chars with a safe fallback string.

    total, critical, high = await _brief_day_counts(brief, date)

    today_start = f"{date}T00:00:00"
    today_end = f"{date}T23:59:59"
    fresh_uploads = await uploads_col.find(
        {"processed": True, "uploaded_at": {"$gte": today_start, "$lte": today_end}},
        {"_id": 0}
    ).sort("uploaded_at", -1).to_list(20)

    try:
        pdf_bytes = await render_pdf_off_loop(generate_brief_pdf, brief, date, total, critical, high, fresh_uploads)
    except Exception as e:
        logger.error(f"PDF generation failed for {date}: {e}")
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {str(e)}")

    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=Rhino_Drishti_Brief_{date}.pdf"}
    )


@router.post("/intelligence/custom-brief", dependencies=[Depends(require_analyst_or_admin)])
async def generate_custom_brief(body: dict):
    region = body.get("region")
    threat_type = body.get("threat_type")
    severity = body.get("severity")
    hours = body.get("hours", 48)
    search = body.get("search")
    title_override = body.get("title", "Custom Intelligence Brief")

    query = {"processed": True}
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
    query["published_at"] = {"$gte": cutoff}

    if region:
        query["state"] = region
    if threat_type:
        query["threat_category"] = threat_type
    if severity:
        query["severity"] = severity
    if search:
        query["$or"] = [
            {"title": {"$regex": re.escape(search), "$options": "i"}},
            {"ai_summary": {"$regex": re.escape(search), "$options": "i"}}
        ]

    items = await intelligence_col.find(query, {"_id": 0}).sort(
        [("priority_score", -1), ("published_at", -1)]
    ).limit(50).to_list(50)

    if not items:
        raise HTTPException(status_code=404, detail="No items match the given filters")

    pdf_bytes = await render_pdf_off_loop(_generate_custom_pdf, items, title_override, region, threat_type, hours)

    filename = f"custom_brief_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M')}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )


@router.get("/weekly-trends")
async def get_weekly_trends():
    daily_severity = {}
    async for doc in intelligence_col.aggregate([
        {"$group": {
            "_id": {"date": {"$substr": ["$published_at", 0, 10]}, "severity": "$severity"},
            "count": {"$sum": 1}
        }},
        {"$sort": {"_id.date": 1}}
    ]):
        date = doc["_id"]["date"]
        sev = doc["_id"]["severity"]
        if date not in daily_severity:
            daily_severity[date] = {"date": date, "critical": 0, "high": 0, "medium": 0, "low": 0, "total": 0}
        daily_severity[date][sev] = doc["count"]
        daily_severity[date]["total"] += doc["count"]

    category_stats = []
    async for doc in intelligence_col.aggregate([
        {"$group": {
            "_id": "$threat_category", "count": {"$sum": 1},
            "critical": {"$sum": {"$cond": [{"$eq": ["$severity", "critical"]}, 1, 0]}},
            "high": {"$sum": {"$cond": [{"$eq": ["$severity", "high"]}, 1, 0]}}
        }},
        {"$sort": {"count": -1}}
    ]):
        if doc["_id"]:
            category_stats.append({"category": doc["_id"], "count": doc["count"], "critical": doc["critical"], "high": doc["high"]})

    state_stats = []
    async for doc in intelligence_col.aggregate([
        {"$group": {
            "_id": "$state", "count": {"$sum": 1},
            "critical": {"$sum": {"$cond": [{"$eq": ["$severity", "critical"]}, 1, 0]}},
            "high": {"$sum": {"$cond": [{"$eq": ["$severity", "high"]}, 1, 0]}}
        }},
        {"$sort": {"count": -1}}
    ]):
        if doc["_id"]:
            state_stats.append({"state": doc["_id"], "count": doc["count"], "critical": doc["critical"], "high": doc["high"]})

    return {
        "daily_severity": sorted(daily_severity.values(), key=lambda x: x["date"])[-14:],
        "category_stats": category_stats,
        "state_stats": state_stats
    }


# ============================================================
# Translation Helpers
# ============================================================

async def translate_brief_for_pdf(brief: dict) -> dict:
    translated = dict(brief)

    if translated.get("key_developments"):
        new_devs = []
        for dev in translated["key_developments"]:
            if isinstance(dev, dict):
                if has_non_latin_chars(dev.get("title", "")):
                    dev["title"] = await translate_to_english(dev["title"])
                if has_non_latin_chars(dev.get("summary", "")):
                    dev["summary"] = await translate_to_english(dev["summary"])
                new_devs.append(dev)
            elif isinstance(dev, str) and has_non_latin_chars(dev):
                new_devs.append(await translate_to_english(dev))
            else:
                new_devs.append(dev)
        translated["key_developments"] = new_devs

    if translated.get("national_news"):
        for news in translated["national_news"]:
            if isinstance(news, dict):
                if has_non_latin_chars(news.get("title", "")):
                    news["title"] = await translate_to_english(news["title"])
                if has_non_latin_chars(news.get("summary", "")):
                    news["summary"] = await translate_to_english(news["summary"])

    if translated.get("international_news"):
        for news in translated["international_news"]:
            if isinstance(news, dict):
                if has_non_latin_chars(news.get("title", "")):
                    news["title"] = await translate_to_english(news["title"])
                if has_non_latin_chars(news.get("summary", "")):
                    news["summary"] = await translate_to_english(news["summary"])

    if translated.get("state_highlights"):
        for state_name, highlight in translated["state_highlights"].items():
            if has_non_latin_chars(highlight):
                translated["state_highlights"][state_name] = await translate_to_english(highlight)

    if has_non_latin_chars(translated.get("analyst_summary", "")):
        translated["analyst_summary"] = await translate_to_english(translated["analyst_summary"])
    if has_non_latin_chars(translated.get("cross_border_insights", "")):
        translated["cross_border_insights"] = await translate_to_english(translated["cross_border_insights"])

    return translated


def clean_for_pdf(text: str) -> str:
    if not text:
        return ""
    if not isinstance(text, str):  # AI output occasionally returns lists/dicts
        text = str(text)
    replacements = {
        '\u201c': '"', '\u201d': '"', '\u2018': "'", '\u2019': "'",
        '\u2013': '-', '\u2014': '-', '\u2026': '...', '\u2022': '*',
        '\u200b': '', '\u200c': '', '\u200d': '',
    }
    for orig, repl in replacements.items():
        text = text.replace(orig, repl)

    if has_non_latin_chars(text):
        return "[Content requires translation - see original source]"

    return text.encode('latin-1', 'pdf_safe').decode('latin-1')


# ============================================================
# Custom PDF Generator
# ============================================================

def _generate_custom_pdf(items: list, title: str, region: str, threat: str, hours: int) -> bytes:
    from fpdf import FPDF
    import pytz
    ist = pytz.timezone("Asia/Kolkata")
    now_ist = datetime.now(timezone.utc).astimezone(ist)

    class CustomPDF(FPDF):
        def header(self):
            self.set_font('Helvetica', 'B', 8)
            self.set_text_color(200, 30, 30)
            self.cell(0, 4, 'RESTRICTED', align='C', new_x="LMARGIN", new_y="NEXT")
            self.ln(2)

        def footer(self):
            self.set_y(-15)
            self.set_font('Helvetica', 'I', 7)
            self.set_text_color(128, 128, 128)
            self.cell(0, 10, f'Page {self.page_no()} | RESTRICTED | Rhino Drishti Elite', align='C')

    pdf = CustomPDF()
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()

    pdf.set_font('Helvetica', 'B', 16)
    pdf.set_text_color(34, 50, 30)
    clean_title = title.encode('latin-1', 'pdf_safe').decode('latin-1')
    pdf.cell(0, 10, clean_title, new_x="LMARGIN", new_y="NEXT")

    pdf.set_font('Helvetica', '', 9)
    pdf.set_text_color(80, 80, 80)
    filter_desc = f"Generated: {now_ist.strftime('%d %b %Y %H:%M IST')} | Window: Last {hours}h"
    if region:
        filter_desc += f" | Region: {region}"
    if threat:
        filter_desc += f" | Threat: {threat}"
    pdf.cell(0, 5, filter_desc, new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 5, f"Total Items: {len(items)}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    effective_w = pdf.w - pdf.l_margin - pdf.r_margin
    for i, item in enumerate(items, 1):
        sev = item.get('severity', 'low').upper()
        priority = item.get('priority_score', 0)
        trajectory = item.get('threat_trajectory', '')

        if sev == 'CRITICAL':
            pdf.set_text_color(200, 30, 30)
        elif sev == 'HIGH':
            pdf.set_text_color(200, 100, 30)
        elif sev == 'MEDIUM':
            pdf.set_text_color(180, 160, 30)
        else:
            pdf.set_text_color(40, 120, 40)

        pdf.set_font('Helvetica', 'B', 10)
        item_title = item.get('title', 'Untitled')[:90]
        clean_item_title = item_title.encode('latin-1', 'pdf_safe').decode('latin-1')
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(effective_w, 6, f'{i}. [{sev}|P{priority}] {clean_item_title}')

        pdf.set_text_color(60, 60, 60)
        pdf.set_font('Helvetica', '', 8)
        meta = f"Source: {item.get('source', '')[:40]} | {item.get('state', '')} | {item.get('published_at', '')[:16]}"
        if trajectory and trajectory != 'INDETERMINATE':
            meta += f" | {trajectory}"
        clean_meta = meta.encode('latin-1', 'pdf_safe').decode('latin-1')
        pdf.set_x(pdf.l_margin)
        pdf.cell(effective_w, 4, clean_meta, new_x="LMARGIN", new_y="NEXT")

        summary = item.get('ai_summary', '')[:400]
        if summary:
            clean_summary = summary.encode('latin-1', 'pdf_safe').decode('latin-1')
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(effective_w, 4, clean_summary)

        why = item.get('why_it_matters', '')[:200]
        if why:
            pdf.set_font('Helvetica', 'I', 8)
            pdf.set_text_color(100, 80, 40)
            clean_why = why.encode('latin-1', 'pdf_safe').decode('latin-1')
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(effective_w, 4, f"Why: {clean_why}")

        pdf.ln(3)

    return pdf.output()


# ============================================================
# Daily Brief PDF Generator
# ============================================================

def generate_brief_pdf(brief: dict, date: str, total: int, critical: int, high: int, fresh_uploads: list = None) -> bytes:
    from fpdf import FPDF

    class BriefPDF(FPDF):
        def header(self):
            self.set_fill_color(30, 35, 25)
            self.rect(0, 0, 210, 30, 'F')
            self.set_font('Helvetica', 'B', 18)
            self.set_text_color(180, 220, 80)
            self.set_y(5)
            self.cell(0, 8, 'RHINO DRISHTI', align='C', new_x="LMARGIN", new_y="NEXT")
            self.set_font('Helvetica', '', 8)
            self.set_text_color(160, 170, 150)
            self.cell(0, 4, 'NER INTELLIGENCE PLATFORM  |  DAILY INTELLIGENCE BRIEF', align='C', new_x="LMARGIN", new_y="NEXT")
            self.set_font('Helvetica', '', 7)
            self.cell(0, 4, f'Classification: RESTRICTED  |  Date: {date}', align='C', new_x="LMARGIN", new_y="NEXT")
            self.set_y(34)

        def footer(self):
            self.set_y(-15)
            self.set_font('Helvetica', 'I', 7)
            self.set_text_color(120, 120, 120)
            self.cell(0, 10, f'Rhino Drishti - Auto-generated Intelligence Brief | Page {self.page_no()}/{{nb}} | RESTRICTED', align='C')

        def section_title(self, title):
            self.set_font('Helvetica', 'B', 12)
            self.set_text_color(50, 60, 40)
            self.set_fill_color(230, 240, 220)
            self.cell(0, 8, f'  {title}', fill=True, new_x="LMARGIN", new_y="NEXT")
            self.ln(2)

        def body_text(self, text):
            self.set_font('Helvetica', '', 9)
            self.set_text_color(40, 40, 40)
            clean_text = text.encode('latin-1', 'pdf_safe').decode('latin-1')
            self.multi_cell(0, 5, clean_text)
            self.ln(2)

        def news_item_with_link(self, index, title, summary, source_url, timestamp=""):
            if self.get_y() > 260:
                self.add_page()

            self.set_font('Helvetica', 'B', 9)
            self.set_text_color(40, 60, 80)
            clean_title = title.encode('latin-1', 'pdf_safe').decode('latin-1')[:150]
            self.multi_cell(0, 5, f'{index}. {clean_title}', new_x="LMARGIN", new_y="NEXT")

            if summary:
                self.set_font('Helvetica', '', 8)
                self.set_text_color(60, 60, 60)
                clean_summary = summary.encode('latin-1', 'pdf_safe').decode('latin-1')[:400]
                if clean_summary:
                    self.multi_cell(0, 4, clean_summary, new_x="LMARGIN", new_y="NEXT")

            if source_url and len(source_url) > 5:
                self.set_font('Helvetica', 'I', 7)
                self.set_text_color(70, 100, 150)
                url_display = source_url[:70] + '...' if len(source_url) > 70 else source_url
                self.cell(0, 4, f'[Source: {url_display}]', new_x="LMARGIN", new_y="NEXT", link=source_url)

            if timestamp:
                self.set_font('Helvetica', 'I', 7)
                self.set_text_color(120, 120, 120)
                self.cell(0, 4, f'Time: {timestamp[:19]}', new_x="LMARGIN", new_y="NEXT")

            self.ln(2)

        def source_mark(self, item, indent):
            """'Reported by N sources' when other outlets carried the story, else 'Single source'."""
            sources = item.get('cluster_sources') or []
            # cluster_size counts links; one outlet posting twice is still one source
            outlets = len({s.get('source') for s in sources if s.get('source')}) if sources else (item.get('cluster_size') or 0)
            self.set_font('Helvetica', 'I', 7)
            if outlets > 1:
                self.set_text_color(110, 110, 110)
                self.cell(0, 3.5, f'{indent}Reported by {outlets} sources', new_x="LMARGIN", new_y="NEXT")
            else:
                self.set_text_color(170, 110, 20)
                self.cell(0, 3.5, f'{indent}Single source - unconfirmed', new_x="LMARGIN", new_y="NEXT")

        def news_item_comprehensive(self, index, item):
            if self.get_y() > 240:
                self.add_page()

            title = item.get('title', '')
            summary = item.get('summary', '')
            source_url = item.get('source_url', '')
            severity = item.get('severity', '')
            state = item.get('state', '')
            priority = item.get('priority_score', 0)

            self.set_font('Helvetica', 'B', 9)
            self.set_text_color(40, 60, 80)
            sev_label = f' [{severity.upper()}]' if severity in ('critical', 'high') else ''
            clean_title = f'{index}. {title}{sev_label}'.encode('latin-1', 'pdf_safe').decode('latin-1')[:180]
            self.multi_cell(0, 5, clean_title, new_x="LMARGIN", new_y="NEXT")
            if item.get('older_item'):
                self.set_font('Helvetica', 'BI', 7)
                self.set_text_color(150, 90, 0)
                self.cell(0, 4, f"  EARLIER ITEM ({str(item.get('timestamp', ''))[:10]}) - included because few new items today",
                          new_x="LMARGIN", new_y="NEXT")

            # Faultline tags from previous 24h cycle assessment
            fl_tags = item.get('faultline_tags', [])
            if fl_tags:
                paoi_tags  = [t for t in fl_tags if t.get('is_priority')]
                other_tags = [t for t in fl_tags if not t.get('is_priority')]
                if paoi_tags:
                    self.set_font('Helvetica', 'B', 7)
                    self.set_text_color(160, 40, 40)
                    tag_str = '[PAOI] ' + ' | '.join(t['name'][:28] for t in paoi_tags[:3])
                    self.cell(0, 4, tag_str.encode('latin-1', 'pdf_safe').decode('latin-1'), new_x="LMARGIN", new_y="NEXT")
                if other_tags:
                    self.set_font('Helvetica', '', 7)
                    self.set_text_color(90, 90, 130)
                    tag_str = 'Faultlines: ' + ' | '.join(t['name'][:28] for t in other_tags[:3])
                    self.cell(0, 4, tag_str.encode('latin-1', 'pdf_safe').decode('latin-1'), new_x="LMARGIN", new_y="NEXT")

            self.source_mark(item, '  ')

            if summary:
                self.set_font('Helvetica', '', 8)
                self.set_text_color(60, 60, 60)
                self.multi_cell(0, 4, summary.encode('latin-1', 'pdf_safe').decode('latin-1')[:500], new_x="LMARGIN", new_y="NEXT")

            why = item.get('why_it_matters', '')
            if why:
                if self.get_y() > 270: self.add_page()
                self.set_font('Helvetica', 'B', 7)
                self.set_text_color(50, 120, 50)
                self.cell(30, 4, 'Why it matters: ', new_x="END")
                self.set_font('Helvetica', '', 7)
                self.set_text_color(80, 80, 80)
                self.multi_cell(0, 4, why.encode('latin-1', 'pdf_safe').decode('latin-1')[:300], new_x="LMARGIN", new_y="NEXT")

            impact = item.get('potential_impact', '')
            if impact:
                if self.get_y() > 270: self.add_page()
                self.set_font('Helvetica', 'B', 7)
                self.set_text_color(180, 120, 30)
                self.cell(30, 4, 'Potential impact: ', new_x="END")
                self.set_font('Helvetica', '', 7)
                self.set_text_color(80, 80, 80)
                self.multi_cell(0, 4, impact.encode('latin-1', 'pdf_safe').decode('latin-1')[:300], new_x="LMARGIN", new_y="NEXT")

            warning = item.get('early_warning', '')
            if warning:
                if self.get_y() > 270: self.add_page()
                self.set_font('Helvetica', 'B', 7)
                self.set_text_color(200, 50, 50)
                self.cell(30, 4, 'EARLY WARNING: ', new_x="END")
                self.set_font('Helvetica', '', 7)
                self.set_text_color(150, 50, 50)
                self.multi_cell(0, 4, warning.encode('latin-1', 'pdf_safe').decode('latin-1')[:300], new_x="LMARGIN", new_y="NEXT")

            flags = item.get('special_flags', [])
            if flags and isinstance(flags, list) and len(flags) > 0:
                self.set_font('Helvetica', 'I', 7)
                self.set_text_color(140, 100, 40)
                flags_text = 'Flags: ' + ' | '.join(str(f) for f in flags[:5])
                self.cell(0, 4, flags_text.encode('latin-1', 'pdf_safe').decode('latin-1')[:150], new_x="LMARGIN", new_y="NEXT")

            actors = item.get('actors', '')
            if actors:
                self.set_font('Helvetica', 'I', 7)
                self.set_text_color(100, 100, 120)
                self.cell(0, 4, f'Actors: {str(actors)[:120]}'.encode('latin-1', 'pdf_safe').decode('latin-1'), new_x="LMARGIN", new_y="NEXT")

            analyst_note = item.get('analyst_note', '')
            if analyst_note:
                if self.get_y() > 270: self.add_page()
                self.set_font('Helvetica', 'B', 7)
                self.set_text_color(100, 50, 160)
                self.cell(0, 4, 'ANALYST NOTE:', new_x="LMARGIN", new_y="NEXT")
                self.set_font('Helvetica', 'I', 8)
                self.set_text_color(70, 40, 120)
                note_clean = analyst_note[:400].encode('latin-1', 'pdf_safe').decode('latin-1')
                self.multi_cell(0, 4, note_clean, new_x="LMARGIN", new_y="NEXT")

            meta_parts = []
            if state: meta_parts.append(f'Region: {state}')
            if priority: meta_parts.append(f'Priority: {priority}')
            if source_url:
                url_display = source_url[:60] + '...' if len(source_url) > 60 else source_url
                meta_parts.append(f'Source: {url_display}')

            if meta_parts:
                self.set_font('Helvetica', 'I', 7)
                self.set_text_color(100, 100, 100)
                meta_text = ' | '.join(meta_parts)
                if source_url:
                    self.cell(0, 4, meta_text.encode('latin-1', 'pdf_safe').decode('latin-1')[:180], new_x="LMARGIN", new_y="NEXT", link=source_url)
                else:
                    self.cell(0, 4, meta_text.encode('latin-1', 'pdf_safe').decode('latin-1')[:180], new_x="LMARGIN", new_y="NEXT")

            self.ln(3)

    pdf = BriefPDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=20)

    pdf.set_fill_color(245, 245, 240)
    pdf.set_draw_color(180, 190, 170)
    pdf.rect(10, pdf.get_y(), 190, 18, 'FD')
    y_start = pdf.get_y() + 3
    pdf.set_xy(15, y_start)
    pdf.set_font('Helvetica', 'B', 9)
    pdf.set_text_color(40, 40, 40)
    pdf.cell(60, 5, f'Items in last 24 hours: {total}')
    pdf.cell(60, 5, f'Critical (24h): {critical}')
    pdf.cell(60, 5, f'High (24h): {high}')
    pdf.set_xy(15, y_start + 7)
    pdf.set_font('Helvetica', '', 8)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 5, 'Covering: Assam, Meghalaya, Mizoram, Manipur, Arunachal Pradesh, Tripura')
    pdf.ln(15)

    # SOCIAL MEDIA PULSE
    pulse = brief.get('social_pulse')
    if pulse and pulse.get('platforms'):
        pdf.section_title('SOCIAL MEDIA PULSE')
        pdf.set_font('Helvetica', '', 9)
        pdf.set_text_color(40, 40, 40)
        platform_labels = {"facebook": "Facebook", "instagram": "Instagram", "twitter": "Twitter/X", "youtube": "YouTube"}
        for plat, stats in pulse['platforms'].items():
            label = platform_labels.get(plat, plat.title())
            pdf.cell(0, 5, f"{label}: {stats['positive_pct']}% positive / {stats['negative_pct']}% negative  ({stats['post_count']} posts scored)",
                     new_x="LMARGIN", new_y="NEXT")
        combined = pulse.get('combined')
        if combined:
            pdf.set_font('Helvetica', 'B', 9)
            pdf.cell(0, 5, f"Combined: {combined['positive_pct']}% positive / {combined['negative_pct']}% negative  ({combined['post_count']} posts total)",
                     new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)

    # NER REGIONAL SECTION
    pdf.section_title('NORTHEAST REGION - KEY DEVELOPMENTS')

    NER_STATES_PDF = ["Assam", "Meghalaya", "Mizoram", "Manipur", "Arunachal Pradesh", "Tripura", "Nagaland", "Sikkim", "Multiple"]
    developments = brief.get('key_developments', [])
    ner_developments = []
    for dev in developments:
        if isinstance(dev, dict):
            state = dev.get('state', '')
            if state in NER_STATES_PDF:
                ner_developments.append(dev)
        else:
            ner_developments.append(dev)

    if ner_developments:
        for i, dev in enumerate(ner_developments, 1):
            if isinstance(dev, dict):
                pdf.news_item_comprehensive(i, dev)
            else:
                pdf.set_font('Helvetica', '', 9)
                pdf.set_text_color(40, 40, 40)
                clean_dev = str(dev).encode('latin-1', 'pdf_safe').decode('latin-1')
                pdf.multi_cell(0, 5, f'{i:02d}. {clean_dev}')
                pdf.ln(1)
    else:
        pdf.body_text('No key developments recorded for this period.')
    pdf.ln(2)

    # CROSS-BORDER INTELLIGENCE
    bd_items = brief.get('cross_border_bangladesh', [])
    mm_items = brief.get('cross_border_myanmar', [])
    if bd_items or mm_items:
        pdf.section_title("CROSS-BORDER INTELLIGENCE")
        pdf.ln(1)

        def _render_cb_section(country_name, items_list):
            if not items_list:
                return
            if pdf.get_y() > 250:
                pdf.add_page()
            pdf.set_font('Helvetica', 'B', 11)
            pdf.set_text_color(30, 60, 40)
            pdf.cell(0, 6, country_name, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
            by_cat = {}
            for item in items_list:
                cat = item.get('category', 'Other')
                by_cat.setdefault(cat, []).append(item)
            for cat_name, cat_items in by_cat.items():
                pdf.set_font('Helvetica', 'I', 9)
                pdf.set_text_color(80, 80, 80)
                cat_clean = cat_name.encode('latin-1', 'pdf_safe').decode('latin-1')
                pdf.cell(0, 5, f"  {cat_clean}", new_x="LMARGIN", new_y="NEXT")
                pdf.ln(0.5)
                for idx, item in enumerate(cat_items, 1):
                    if pdf.get_y() > 260:
                        pdf.add_page()
                    severity = (item.get('severity', '') or '').upper()
                    sev_marker = f"[{severity}] " if severity and severity != "MEDIUM" else ""
                    raw_title = item.get('title', '')
                    title_text = f"  {idx}. {sev_marker}{raw_title}"
                    title_clean = title_text.encode('latin-1', 'pdf_safe').decode('latin-1')[:150]
                    pdf.set_font('Helvetica', 'B', 9)
                    pdf.set_text_color(40, 60, 80)
                    pdf.multi_cell(0, 4.5, title_clean, new_x="LMARGIN", new_y="NEXT")
                    pdf.source_mark(item, '     ')
                    # Faultline tags from previous 24h cycle
                    fl_tags = item.get('faultline_tags', [])
                    if fl_tags:
                        paoi_fl  = [t for t in fl_tags if t.get('is_priority')]
                        other_fl = [t for t in fl_tags if not t.get('is_priority')]
                        if paoi_fl:
                            pdf.set_font('Helvetica', 'B', 7)
                            pdf.set_text_color(160, 40, 40)
                            tag_str = '     [PAOI] ' + ' | '.join(t['name'][:28] for t in paoi_fl[:3])
                            pdf.cell(0, 3.5, tag_str.encode('latin-1', 'pdf_safe').decode('latin-1'), new_x="LMARGIN", new_y="NEXT")
                        if other_fl:
                            pdf.set_font('Helvetica', '', 7)
                            pdf.set_text_color(90, 90, 130)
                            tag_str = '     Faultlines: ' + ' | '.join(t['name'][:28] for t in other_fl[:3])
                            pdf.cell(0, 3.5, tag_str.encode('latin-1', 'pdf_safe').decode('latin-1'), new_x="LMARGIN", new_y="NEXT")
                    summary = item.get('summary', '')
                    if summary:
                        pdf.set_font('Helvetica', '', 8)
                        pdf.set_text_color(40, 40, 40)
                        s_clean = summary[:300].encode('latin-1', 'pdf_safe').decode('latin-1')
                        pdf.multi_cell(0, 4, f"     {s_clean}", new_x="LMARGIN", new_y="NEXT")
                    source = item.get('source', '')
                    if source:
                        pdf.set_font('Helvetica', 'I', 7)
                        pdf.set_text_color(100, 100, 100)
                        source_clean = str(source)[:80].encode('latin-1', 'pdf_safe').decode('latin-1')
                        pdf.cell(0, 3.5, f"     Source: {source_clean}", new_x="LMARGIN", new_y="NEXT")
                    pdf.ln(1)
            pdf.ln(1)

        _render_cb_section("BANGLADESH", bd_items)
        _render_cb_section("MYANMAR", mm_items)
        pdf.ln(2)

    # NATIONAL & INTERNATIONAL NEWS
    national_items_pdf = brief.get('national_news', [])
    intl_items_pdf = brief.get('international_news', [])
    if national_items_pdf or intl_items_pdf:
        pdf.section_title('NATIONAL & INTERNATIONAL INTELLIGENCE')
        pdf.ln(1)
        all_ni = [("National", national_items_pdf), ("International", intl_items_pdf)]
        for sub_label, sub_items in all_ni:
            if not sub_items:
                continue
            if pdf.get_y() > 250:
                pdf.add_page()
            pdf.set_font('Helvetica', 'B', 11)
            pdf.set_text_color(30, 50, 80)
            pdf.cell(0, 6, sub_label, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
            for idx, item in enumerate(sub_items, 1):
                if pdf.get_y() > 260:
                    pdf.add_page()
                severity = (item.get('severity', '') or '').upper()
                sev_marker = f"[{severity}] " if severity and severity not in ("MEDIUM", "LOW") else ""
                raw_title = item.get('title', '')
                title_clean = f"  {idx}. {sev_marker}{raw_title}".encode('latin-1', 'pdf_safe').decode('latin-1')[:160]
                pdf.set_font('Helvetica', 'B', 9)
                pdf.set_text_color(40, 60, 80)
                pdf.multi_cell(0, 4.5, title_clean, new_x="LMARGIN", new_y="NEXT")
                pdf.source_mark(item, '     ')
                # Faultline tags
                fl_tags = item.get('faultline_tags', [])
                if fl_tags:
                    paoi_fl = [t for t in fl_tags if t.get('is_priority')]
                    other_fl = [t for t in fl_tags if not t.get('is_priority')]
                    if paoi_fl:
                        pdf.set_font('Helvetica', 'B', 7)
                        pdf.set_text_color(160, 40, 40)
                        tag_str = '     [PAOI] ' + ' | '.join(t['name'][:28] for t in paoi_fl[:3])
                        pdf.cell(0, 3.5, tag_str.encode('latin-1', 'pdf_safe').decode('latin-1'), new_x="LMARGIN", new_y="NEXT")
                    if other_fl:
                        pdf.set_font('Helvetica', '', 7)
                        pdf.set_text_color(90, 90, 130)
                        tag_str = '     Faultlines: ' + ' | '.join(t['name'][:28] for t in other_fl[:3])
                        pdf.cell(0, 3.5, tag_str.encode('latin-1', 'pdf_safe').decode('latin-1'), new_x="LMARGIN", new_y="NEXT")
                summary = item.get('summary', '')
                if summary:
                    pdf.set_font('Helvetica', '', 8)
                    pdf.set_text_color(40, 40, 40)
                    pdf.multi_cell(0, 4, f"     {summary[:280].encode('latin-1', 'pdf_safe').decode('latin-1')}", new_x="LMARGIN", new_y="NEXT")
                source = item.get('source', '')
                if source:
                    pdf.set_font('Helvetica', 'I', 7)
                    pdf.set_text_color(100, 100, 100)
                    pdf.cell(0, 3.5, f"     Source: {str(source)[:80].encode('latin-1', 'pdf_safe').decode('latin-1')}", new_x="LMARGIN", new_y="NEXT")
                pdf.ln(1)
        pdf.ln(2)

    # UPLOADED DOCUMENT INSIGHTS
    ner_keywords = ['assam', 'meghalaya', 'mizoram', 'manipur', 'arunachal', 'tripura', 'nagaland',
                    'northeast', 'ner', 'nscn', 'ulfa', 'pla', 'rpf', 'myanmar', 'border',
                    'insurgency', 'militant', 'security force', 'army', 'bsf', 'crpf', 'assam rifles']
    same_date_docs = []
    for doc in (fresh_uploads or []):
        analysis_text = (str(doc.get('ai_analysis', '')) + str(doc.get('extracted_text', '')) + str(doc.get('filename', ''))).lower()
        if any(kw in analysis_text for kw in ner_keywords):
            same_date_docs.append(doc)

    if same_date_docs:
        pdf.section_title('UPLOADED DOCUMENT INSIGHTS')
        for i, doc in enumerate(same_date_docs[:10], 1):
            pdf.set_font('Helvetica', 'B', 9)
            pdf.set_text_color(80, 60, 40)
            filename = str(doc.get('filename', 'Unknown Document')).encode('latin-1', 'pdf_safe').decode('latin-1')
            pdf.cell(0, 5, f'{i}. {filename}', new_x="LMARGIN", new_y="NEXT")

            pdf.set_font('Helvetica', '', 8)
            pdf.set_text_color(60, 60, 60)
            analysis = doc.get('ai_analysis', doc.get('content_summary', ''))[:500]
            clean_analysis = analysis.encode('latin-1', 'pdf_safe').decode('latin-1')
            pdf.multi_cell(0, 4, clean_analysis)
            pdf.ln(2)

    # PATTERN INSIGHTS
    pattern_insights = brief.get('pattern_insights', [])
    if pattern_insights:
        pdf.section_title('PATTERN DETECTION - ESCALATION WARNINGS')
        for i, p in enumerate(pattern_insights[:10], 1):
            risk = p.get('escalation_risk', 'LOW')
            region = p.get('region', 'Unknown')
            detail = p.get('detail', p.get('pattern_type', ''))
            events = p.get('event_count', 0)
            avg_pri = p.get('avg_priority_score', 0)
            window = p.get('window_days', 7)

            if risk == 'CRITICAL':
                pdf.set_text_color(200, 30, 30)
            elif risk == 'HIGH':
                pdf.set_text_color(200, 100, 30)
            elif risk == 'MODERATE':
                pdf.set_text_color(180, 160, 30)
            else:
                pdf.set_text_color(40, 120, 40)

            pdf.set_font('Helvetica', 'B', 9)
            header = f'{i}. [{risk}] {region} - {detail}'
            clean_header = header.encode('latin-1', 'pdf_safe').decode('latin-1')
            pdf.cell(0, 5, clean_header, new_x="LMARGIN", new_y="NEXT")

            pdf.set_font('Helvetica', '', 8)
            pdf.set_text_color(80, 80, 80)
            stats_line = f'   {events} events in {window} days | Avg Priority: {avg_pri}'
            pdf.cell(0, 4, stats_line, new_x="LMARGIN", new_y="NEXT")

            samples = p.get('sample_titles', [])
            if samples:
                pdf.set_font('Helvetica', 'I', 7)
                pdf.set_text_color(100, 100, 100)
                for title in samples[:2]:
                    clean_t = str(title).encode('latin-1', 'pdf_safe').decode('latin-1')[:120]
                    pdf.cell(0, 4, f'     - {clean_t}', new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)

    # ANALYST SUMMARY
    pdf.add_page()
    pdf.section_title('ANALYST ASSESSMENT')
    summary = brief.get('analyst_summary', 'No analyst summary available.')
    pdf.body_text(summary)
    pdf.ln(2)

    pdf.ln(5)
    pdf.set_font('Helvetica', 'B', 8)
    pdf.set_text_color(150, 50, 50)
    pdf.cell(0, 5, 'DISTRIBUTION: RESTRICTED | FOR AUTHORIZED PERSONNEL ONLY', align='C')

    return pdf.output()


# ============================================================
# Brief Generation Logic
# ============================================================

def pick_prior_brief(prev_day: Optional[dict], any_previous: Optional[dict]) -> Optional[dict]:
    """The earlier brief the new one follows: yesterday's, else the newest older one."""
    for b in (prev_day, any_previous):
        if b and (b.get("window_end") or b.get("generated_at")):
            return b
    return None


def choose_brief_window(date: str, today: str, now_utc: datetime, prior: Optional[dict]) -> tuple:
    """(start_iso, end_iso_or_None) in UTC. end is None for today's open window.

    Past date: 06:00 IST that day, minus 24 h. Today: from the prior brief's
    `window_end or generated_at` (a back-filled old brief carries an old
    window_end, so it cannot push the window forward), capped at 48 h.
    """
    if date < today:
        end = datetime.strptime(date, "%Y-%m-%d").replace(hour=6, tzinfo=IST).astimezone(timezone.utc)
        return (end - timedelta(hours=24)).isoformat(), end.isoformat()
    if prior:
        start = prior.get("window_end") or prior["generated_at"]
    else:
        today_0600 = now_utc.astimezone(IST).replace(hour=6, minute=0, second=0, microsecond=0)
        start = (today_0600 - timedelta(days=1)).astimezone(timezone.utc).isoformat()
    return max(start, (now_utc - timedelta(hours=48)).isoformat()), None


def _published_range(lower: str, upper: Optional[str]) -> dict:
    return {"$gte": lower, **({"$lte": upper} if upper else {})}


async def generate_brief_for_date(date: str):
    import re

    now_utc = datetime.now(timezone.utc)
    today = ist_today()

    previous_date = (datetime.strptime(date, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
    prior_fields = {"_id": 0, "generated_at": 1, "window_end": 1, "included_item_ids": 1, "date": 1, "event_fingerprints": 1}

    prev_day_brief = await briefs_col.find_one(
        {"date": previous_date}, prior_fields, sort=[("generated_at", -1)]
    )
    any_previous_brief = await briefs_col.find_one(
        {"date": {"$lt": date}}, prior_fields, sort=[("date", -1)]
    )

    prev_brief_for_fingerprints = pick_prior_brief(prev_day_brief, any_previous_brief)
    previous_item_ids = set((prev_brief_for_fingerprints or {}).get("included_item_ids") or [])
    cutoff_utc, window_end_utc = choose_brief_window(date, today, now_utc, prev_brief_for_fingerprints)
    # Upper bound applies to past-date runs only; today's run stays open-ended.
    # Reach of quiet-day top-ups is measured from the window's end.
    reach_from = datetime.fromisoformat(window_end_utc) if window_end_utc else now_utc
    window_end_stored = window_end_utc or now_utc.isoformat()
    logger.info(f"Brief window for {date}: {cutoff_utc} -> {window_end_utc or 'now'}")

    logger.info(f"Excluding {len(previous_item_ids)} items from previous briefs")

    # Title dedup helpers
    def normalize_title(title):
        t = (title or "").lower().strip()
        t = re.sub(r'[^a-z0-9\s]', '', t)
        t = re.sub(r'\s+', ' ', t).strip()
        return t

    def extract_key_entities(title):
        t = (title or "").lower()
        entities = set()
        known_orgs = ['ulfa', 'nscn', 'rpf', 'pla', 'hnlc', 'gnla', 'kla', 'mnf', 'unlf', 'prepak', 'knf', 'arsa', 'tnla', 'mndaa', 'assam rifles', 'bsf', 'crpf', 'army']
        known_places = ['manipur', 'assam', 'meghalaya', 'mizoram', 'tripura', 'arunachal', 'nagaland',
                        'tinsukia', 'changlang', 'tamenglong', 'imphal', 'dimapur', 'guwahati', 'silchar',
                        'agartala', 'shillong', 'aizawl', 'itanagar', 'kohima', 'myanmar', 'bangladesh',
                        'dhaka', 'chittagong', 'cox', 'kangpokpi', 'churachandpur', 'jiribam', 'moreh',
                        'silchar', 'cachar', 'jorhat', 'dibrugarh', 'numaligarh', 'barak']
        # Use stems so "injures/injured", "kills/killed", "arrests/arrested", "seizes/seized" all match
        known_event_stems = ['rpg', 'grenade', 'gunfire', 'gunfight', 'bomb', 'blast', 'attack', 'ambush',
                             'shootout', 'firing', 'seiz', 'arrest', 'kill', 'injur', 'rally', 'protest',
                             'blockade', 'bandh', 'crackdown', 'highway', 'smuggl']
        known_people = ['gadkari', 'himanta', 'sarma', 'jaishankar', 'doval', 'shah']

        for org in known_orgs:
            if org in t:
                entities.add(org)
        for place in known_places:
            if place in t:
                entities.add(place)
        for stem in known_event_stems:
            if stem in t:
                entities.add(stem)
        for person in known_people:
            if person in t:
                entities.add(person)
        # Significant numbers: count ≥ 5 or appearing next to casualty/people words
        numbers = re.findall(r'\b(\d+)\s*(?:killed|injur|arrest|seiz|dead|bangladeshi|bangladeshis|people|person|soldier|militant|worker|member|crore|lakh)\b', t)
        for n in re.findall(r'\b(\d+)\b', t):
            if int(n) >= 5:
                numbers.append(n)
        for n in set(numbers):
            entities.add(f"n_{n}")
        return entities

    def is_duplicate_title(new_title, seen_titles, seen_entities_list, threshold=0.40):
        norm_new = normalize_title(new_title)
        if not norm_new or len(norm_new) < 10:
            return False
        new_words = set(norm_new.split())
        new_entities = extract_key_entities(new_title)
        from fusion_engine import extract_event_counts
        new_counts = extract_event_counts(new_title)

        for i, seen in enumerate(seen_titles):
            seen_words = set(seen.split())
            if not seen_words:
                continue
            seen_counts = extract_event_counts(seen)
            if new_counts and seen_counts and new_counts != seen_counts:
                continue  # different casualty/arrest counts = different events
            overlap = len(new_words & seen_words)
            total = max(len(new_words), len(seen_words))
            word_sim = overlap / total if total > 0 else 0

            seen_ents = seen_entities_list[i] if i < len(seen_entities_list) else set()
            if new_entities and seen_ents:
                ent_overlap = len(new_entities & seen_ents)

                if ent_overlap >= 3:
                    return True
                if ent_overlap >= 2 and word_sim >= 0.20:
                    return True

            if word_sim >= threshold:
                return True
        return False

    # Build inter-brief fingerprints from previous brief to catch same-story re-coverage
    prev_fp_titles: list = []
    prev_fp_entities: list = []
    if prev_brief_for_fingerprints:
        for fp in (prev_brief_for_fingerprints.get("event_fingerprints") or []):
            words = fp.get("words") or []
            ents = set(fp.get("entities") or [])
            if words:
                prev_fp_titles.append(" ".join(words))
                prev_fp_entities.append(ents)

    def is_cross_brief_duplicate(title: str) -> bool:
        """Returns True if this title is already covered in the previous brief."""
        if not prev_fp_titles:
            return False
        return is_duplicate_title(title, prev_fp_titles, prev_fp_entities, threshold=0.55)

    # 1. GET CRITICAL/HIGH ITEMS
    base_filter = {"processed": True, "published_at": _published_range(cutoff_utc, window_end_utc)}
    if previous_item_ids:
        base_filter["id"] = {"$nin": list(previous_item_ids)}

    # Exclude non-primary cluster members — each story appears once (the primary)
    _cluster_primary_filter = {"$nor": [
        {"cluster_id": {"$exists": True, "$ne": None}, "is_cluster_primary": {"$ne": True}}
    ]}

    critical_high_items = await intelligence_col.find(
        {
            **base_filter,
            **_cluster_primary_filter,
            "$or": [
                {"severity": {"$in": ["critical", "high"]}},
                {"priority_score": {"$gte": 60}}
            ]
        },
        {"_id": 0}
    ).sort([("priority_score", -1), ("published_at", -1)]).to_list(100)

    if len(critical_high_items) < 5:
        logger.info(f"Brief: Only {len(critical_high_items)} items in time window, expanding to 7d")
        # Fallback still respects a maximum 7-day window so the brief never
        # surfaces items older than one week.
        fallback_cutoff = (reach_from - timedelta(days=7)).isoformat()
        fallback_filter = {
            "processed": True,
            "published_at": _published_range(fallback_cutoff, window_end_utc),
        }
        if previous_item_ids:
            fallback_filter["id"] = {"$nin": list(previous_item_ids)}
        fallback_items = await intelligence_col.find(
            {
                **fallback_filter,
                "$or": [
                    {"severity": {"$in": ["critical", "high"]}},
                    {"priority_score": {"$gte": 60}}
                ]
            },
            {"_id": 0}
        ).sort([("priority_score", -1), ("published_at", -1)]).limit(30).to_list(30)
        existing_urls = set(i.get("source_url") for i in critical_high_items)
        for item in fallback_items:
            if item.get("source_url") not in existing_urls:
                critical_high_items.append(item)
                existing_urls.add(item.get("source_url"))

    seen_titles = []
    seen_entities = []
    deduped_critical = []
    for item in critical_high_items:
        title = item.get("title", "")
        if not is_duplicate_title(title, seen_titles, seen_entities):
            deduped_critical.append(item)
            seen_titles.append(normalize_title(title))
            seen_entities.append(extract_key_entities(title))

    logger.info(f"Brief: {len(critical_high_items)} critical/high items found, {len(deduped_critical)} after title dedup")

    # 2. GET NER REGIONAL ITEMS
    ner_states_full = NER_STATES + ["Nagaland", "Sikkim", "Multiple"]
    ner_query = {
        "processed": True,
        "published_at": _published_range(cutoff_utc, window_end_utc),
        "state": {"$in": ner_states_full},
        "$or": [
            {"priority_score": {"$gte": 30}},
            {"tags": {"$exists": True, "$ne": []}},
            {"severity": {"$in": ["critical", "high", "medium"]}}
        ],
        **_cluster_primary_filter,
    }
    if previous_item_ids:
        ner_query["id"] = {"$nin": list(previous_item_ids)}

    ner_items = await intelligence_col.find(
        ner_query, {"_id": 0}
    ).sort([("priority_score", -1), ("published_at", -1)]).limit(80).to_list(80)

    if len(ner_items) < 5:
        logger.info(f"Brief: Only {len(ner_items)} NER items in window, expanding")
        fallback_ner_query = {
            "processed": True,
            "state": {"$in": ner_states_full},
            "severity": {"$in": ["critical", "high", "medium"]},
            # Same 7-day limit as the other quiet-day fallback above.
            "published_at": _published_range((reach_from - timedelta(days=7)).isoformat(), window_end_utc),
        }
        if previous_item_ids:
            fallback_ner_query["id"] = {"$nin": list(previous_item_ids)}
        fallback_ner = await intelligence_col.find(
            fallback_ner_query, {"_id": 0}
        ).sort([("priority_score", -1), ("published_at", -1)]).limit(40).to_list(40)
        existing_urls = set(i.get("source_url") for i in ner_items)
        for item in fallback_ner:
            if item.get("source_url") not in existing_urls:
                ner_items.append(item)
                existing_urls.add(item.get("source_url"))

    seen_sources = {}
    diverse_ner_items = []
    for item in ner_items:
        title = item.get("title", "")
        source = item.get("source", "Unknown")
        if is_duplicate_title(title, seen_titles, seen_entities):
            continue
        if is_cross_brief_duplicate(title):
            continue
        if source not in seen_sources:
            seen_sources[source] = 0
        if seen_sources[source] < 4:
            diverse_ner_items.append(item)
            seen_sources[source] += 1
            seen_titles.append(normalize_title(title))
            seen_entities.append(extract_key_entities(title))

    logger.info(f"Brief: {len(ner_items)} NER items, {len(diverse_ner_items)} after dedup from {len(seen_sources)} sources")

    # 3. GET NATIONAL NEWS
    # Dynamically get all national source names from rss_fetcher
    from rss_fetcher import RSS_SOURCES
    national_source_names = [s["name"] for s in RSS_SOURCES if s.get("category") == "national"]
    # Also include government sources
    govt_source_names = [s["name"] for s in RSS_SOURCES if s.get("category") == "government"]
    all_national_sources = national_source_names + govt_source_names

    national_query = {
        "processed": True,
        "is_relevant": True,
        "published_at": _published_range(cutoff_utc, window_end_utc),
        "source": {"$in": all_national_sources},
        "state": {"$nin": NER_STATES + ["Bangladesh", "Myanmar", "Multiple"]},
        "severity": {"$in": ["critical", "high", "medium"]},
        **_cluster_primary_filter,
    }
    if previous_item_ids:
        national_query["id"] = {"$nin": list(previous_item_ids)}
    national_items = await intelligence_col.find(
        national_query, {"_id": 0}
    ).sort([("priority_score", -1), ("published_at", -1)]).limit(30).to_list(30)

    # Strict filter: only security/defense/strategic relevant national news
    NATIONAL_EXCLUDE_KEYWORDS = [
        'cricket', 'football', 'sports', 'match', 'tournament', 'celebrity', 'entertainment',
        'movie', 'film', 'music', 'concert', 'festival', 'recipe', 'fashion', 'lifestyle',
        'wedding', 'divorce', 'animal', 'zoo', 'weather forecast', 'horoscope', 'lottery',
        'quiz', 'game show', 'reality show', 'bollywood', 'tollywood', 'ipl', 'champions league',
        'chelsea', 'goalkeeper', 'striker', 'midfielder', 'coach', 'player', 'oscar', 'grammy',
        'tequila', 'cruise ship', 'volcano', 'mars', 'neolithic', 'dinosaur', 'pulp fiction',
        'murder-suicide', 'colorado river', 'phd scholar', 'assassinated', 'candace owens',
    ]

    def is_relevant_national(item):
        title = (item.get("title", "") or "").lower()
        summary = (item.get("ai_summary", "") or "").lower()
        content = title + " " + summary
        # Reject noise
        for kw in NATIONAL_EXCLUDE_KEYWORDS:
            if kw in content:
                return False
        # Must have meaningful priority or security tags
        if item.get("priority_score", 0) >= 40:
            return True
        tags = item.get("tags", [])
        security_tags = ["Military", "Border", "Insurgency", "Cross-border", "Arms", "Drug",
                         "Security", "Foreign", "Defence", "Infrastructure", "Political",
                         "Cyber", "Strategic", "Immigration"]
        for tag in tags:
            for st in security_tags:
                if st.lower() in tag.lower():
                    return True
        return False

    military_national = [item for item in national_items if is_relevant_national(item)]

    logger.info(f"Brief: {len(national_items)} national items, {len(military_national)} military-relevant")

    # 4. GET INTERNATIONAL NEWS
    intl_query = {
        "processed": True,
        "published_at": _published_range(cutoff_utc, window_end_utc),
        "$or": [
            {"state": {"$in": ["Bangladesh", "Myanmar"]}},
            {"countries_involved": {"$in": ["China", "Pakistan"]}},
            {"priority_score": {"$gte": 35}},
            {"severity": {"$in": ["critical", "high"]}},
            {"tags": {"$in": [
                "Military Movement", "Cross-border Movement", "Insurgency / Militancy",
                "Foreign Influence (China/Pakistan/USA)", "Border Security", "Arms Smuggling",
                "Drug Trafficking", "Illegal Immigration", "Bangladesh Internal Dynamics",
                "Myanmar Instability", "Infrastructure / Logistics"
            ]}}
        ],
        "state": {"$nin": NER_STATES + ["Multiple", "India", ""]},
        **_cluster_primary_filter,
    }
    if previous_item_ids:
        intl_query["id"] = {"$nin": list(previous_item_ids)}
    international_items = await intelligence_col.find(
        intl_query, {"_id": 0}
    ).sort([("priority_score", -1), ("published_at", -1)]).limit(40).to_list(40)

    EXCLUDE_KEYWORDS = [
        'cricket', 'football', 'sports', 'match', 'tournament', 'celebrity', 'entertainment',
        'movie', 'film', 'music', 'concert', 'festival', 'recipe', 'fashion', 'lifestyle',
        'wedding', 'divorce', 'sparrow', 'bird', 'animal', 'zoo', 'weather forecast',
        'horoscope', 'lottery', 'quiz', 'game show', 'reality show', 'bollywood', 'tollywood',
        'chelsea', 'goalkeeper', 'striker', 'midfielder', 'coach', 'player'
    ]

    def is_strategic_news(item):
        title = (item.get("title", "") or "").lower()
        summary = (item.get("ai_summary", "") or "").lower()
        content = title + " " + summary
        for kw in EXCLUDE_KEYWORDS:
            if kw in content:
                return False
        if item.get("priority_score", 0) >= 35:
            return True
        tags = item.get("tags", [])
        security_tags = ["Military", "Border", "Insurgency", "Cross-border", "Arms", "Drug", "Security", "Foreign"]
        for tag in tags:
            for st in security_tags:
                if st.lower() in tag.lower():
                    return True
        return False

    strategic_intl_items = [item for item in international_items if is_strategic_news(item)]

    seen_intl_sources = {}
    diverse_intl_items = []
    for item in strategic_intl_items:
        title = item.get("title", "")
        source = item.get("source", "Unknown")
        if is_duplicate_title(title, seen_titles, seen_entities):
            continue
        if is_cross_brief_duplicate(title):
            continue
        if source not in seen_intl_sources:
            seen_intl_sources[source] = 0
        if seen_intl_sources[source] < 3:
            diverse_intl_items.append(item)
            seen_intl_sources[source] += 1
            seen_titles.append(normalize_title(title))
            seen_entities.append(extract_key_entities(title))

    logger.info(f"Brief: {len(international_items)} intl items, {len(strategic_intl_items)} strategic, {len(diverse_intl_items)} deduplicated")

    # 5. PATTERN INSIGHTS
    from pattern_engine import detect_patterns
    try:
        detected_patterns = await detect_patterns(db)
    except Exception as e:
        logger.warning(f"Pattern detection failed during brief gen: {e}")
        detected_patterns = await patterns_col.find({}, {"_id": 0}).to_list(50)

    # 6. UPLOADED DOCUMENT INSIGHTS (only for current brief period)
    uploaded_docs = await uploads_col.find(
        {"processed": True, "uploaded_at": _published_range(cutoff_utc, window_end_utc)},
        {"_id": 0}
    ).sort("uploaded_at", -1).limit(10).to_list(10)

    # 7. GENERATE AI BRIEF
    items_for_ai = deduped_critical + diverse_ner_items[:20]

    try:
        from ai_pipeline import generate_daily_brief_ai
        brief_data = await generate_daily_brief_ai(items_for_ai, date)
    except Exception as e:
        logger.error(f"AI brief generation failed: {e}")
        brief_data = generate_manual_brief(items_for_ai, date)

    # 8. BUILD KEY DEVELOPMENTS
    def build_brief_item(item):
        result = {
            "id": item.get("id", ""),  # used for faultline-tag enrichment
            "title": item.get("title", ""),
            "summary": item.get("ai_summary", ""),
            "source_url": item.get("source_url", ""),
            "timestamp": item.get("published_at", ""),
            "severity": item.get("severity", "medium"),
            "priority_score": item.get("priority_score", 0),
            "state": item.get("state", ""),
            "source": item.get("source", ""),
        }
        # Quiet-day top-ups come from before this brief's window: say so.
        if (item.get("published_at") or cutoff_utc) < cutoff_utc:
            result["older_item"] = True
        # Carry cluster metadata so PDF can show "Reported by N sources"
        cluster_size = item.get("cluster_size", 0)
        if cluster_size and cluster_size > 1:
            result["cluster_size"] = cluster_size
            result["cluster_sources"] = item.get("cluster_sources", [])
        if item.get("why_it_matters"):
            result["why_it_matters"] = item["why_it_matters"]
        if item.get("potential_impact"):
            result["potential_impact"] = item["potential_impact"]
        if item.get("early_warning_signal"):
            result["early_warning"] = item["early_warning_signal"]
        if item.get("special_flags"):
            flags = item["special_flags"]
            result["special_flags"] = flags if isinstance(flags, list) else [str(flags)]
        if item.get("actors"):
            actors = item["actors"]
            result["actors"] = ", ".join(actors) if isinstance(actors, list) else str(actors)
        if item.get("attention_level") and item["attention_level"] != "Routine Monitoring":
            result["attention_level"] = item["attention_level"]
        analyst_enhancement = item.get("analyst_enhancement") or {}
        if isinstance(analyst_enhancement, dict):
            note = analyst_enhancement.get("analyst_note", "")
            if note and isinstance(note, str) and note.strip():
                result["analyst_note"] = note.strip()
        return result

    key_developments = []
    added_ids = set()
    cluster_ids_in_brief = set()  # track cluster_ids so we can exclude siblings from next brief

    NER_STATES_FULL = NER_STATES + ["Nagaland", "Sikkim", "Multiple"]
    for item in deduped_critical:
        item_id = item.get("id")
        if item_id and item_id not in added_ids:
            if item.get("state") in NER_STATES_FULL:
                key_developments.append(build_brief_item(item))
                added_ids.add(item_id)
                if item.get("cluster_id"):
                    cluster_ids_in_brief.add(item["cluster_id"])

    for item in diverse_ner_items:
        item_id = item.get("id")
        if item_id and item_id not in added_ids:
            key_developments.append(build_brief_item(item))
            added_ids.add(item_id)
            if item.get("cluster_id"):
                cluster_ids_in_brief.add(item["cluster_id"])

    brief_data["key_developments"] = key_developments

    # 9. NATIONAL NEWS
    national_deduped = []
    for item in military_national:
        title = item.get("title", "")
        item_id = item.get("id")
        if item_id not in added_ids and not is_duplicate_title(title, seen_titles, seen_entities) and not is_cross_brief_duplicate(title):
            national_deduped.append(build_brief_item(item))
            seen_titles.append(normalize_title(title))
            seen_entities.append(extract_key_entities(title))
            if item_id:
                added_ids.add(item_id)
            if item.get("cluster_id"):
                cluster_ids_in_brief.add(item["cluster_id"])
    brief_data["national_news"] = national_deduped[:15]

    # 10. INTERNATIONAL NEWS
    intl_built = []
    for item in diverse_intl_items:
        item_id = item.get("id")
        if item_id not in added_ids:
            intl_built.append({
                **build_brief_item(item),
                "countries": ", ".join(item.get("countries_involved", [])) if isinstance(item.get("countries_involved"), list) else str(item.get("countries_involved", "")),
            })
            if item_id:
                added_ids.add(item_id)
            if item.get("cluster_id"):
                cluster_ids_in_brief.add(item["cluster_id"])
    brief_data["international_news"] = intl_built

    # 10.5 CROSS-BORDER INTELLIGENCE (Bangladesh & Myanmar)
    # Use the same cutoff_utc as the rest of the brief (previous brief's generation
    # time) so the same BD/MM articles never appear in consecutive briefs.
    # 7-day hard cap kept as safety net for gap days.
    from routers.cross_border import _auto_categorize, CATEGORY_LABELS
    seven_days_ago = (reach_from - timedelta(days=7)).isoformat()
    cb_cutoff = max(cutoff_utc, seven_days_ago)
    cb_query = {
        "processed": True,
        "ai_summary": {"$exists": True, "$ne": ""},
        "severity": {"$nin": ["low", "LOW"]},
        "published_at": _published_range(cb_cutoff, window_end_utc),
        "$or": [
            {"is_cross_border": True},
            {"countries_involved": {"$elemMatch": {"$in": ["Bangladesh", "Myanmar"]}}},
            {"state": {"$in": ["Bangladesh", "Myanmar"]}},
        ],
        **_cluster_primary_filter,
    }
    if previous_item_ids:
        cb_query["id"] = {"$nin": list(previous_item_ids)}
    cb_items = await intelligence_col.find(
        cb_query, {"_id": 0}
    ).sort("priority_score", -1).limit(80).to_list(80)

    BD_KW = {"bangladesh", "dhaka", "bgb", "rohingya", "cox's bazar", "chittagong", "sylhet", "awami league", "bnp", "hasina", "yunus"}
    MM_KW = {"myanmar", "burma", "tatmadaw", "chin state", "sagaing", "rakhine", "kachin", "shan state", "tamu", "nscn", "junta", "min aung hlaing"}

    bd_brief_items = []
    mm_brief_items = []
    for item in cb_items:
        if not item.get("ai_summary"):
            continue
        if has_non_latin_chars(item.get("title", "") or ""):
            continue
        state_val = (item.get("state", "") or "").lower()
        text_all = ((item.get("title", "") or "") + " " + (item.get("ai_summary", "") or "")).lower()
        cat = _auto_categorize(item)
        cat_label = CATEGORY_LABELS.get(cat, cat.replace("_", " ").title() if cat else "Other")
        brief_item = {**build_brief_item(item), "category": cat_label}

        if state_val == "bangladesh" or any(kw in text_all for kw in BD_KW):
            bd_brief_items.append(brief_item)
        elif state_val == "myanmar" or any(kw in text_all for kw in MM_KW):
            mm_brief_items.append(brief_item)

    # Deduplicate by title within each section, also applying cross-brief filter
    def _dedup_cb(items):
        seen = []
        result = []
        for item in items:
            title = item.get("title", "")
            norm = normalize_title(title)
            if is_cross_brief_duplicate(title):
                continue
            if not any(title_similarity(norm, s) > 0.5 for s in seen):
                result.append(item)
                seen.append(norm)
        return result

    def title_similarity(a, b):
        wa, wb = set(a.split()), set(b.split())
        if not wa or not wb:
            return 0
        return len(wa & wb) / max(len(wa), len(wb))

    bd_brief_items = _dedup_cb(bd_brief_items)[:15]
    mm_brief_items = _dedup_cb(mm_brief_items)[:15]

    # Track CB items in added_ids (built dicts, cluster_id not present — use cb_items raw list)
    cb_ids_included = {item.get("id") for item in bd_brief_items + mm_brief_items if item.get("id")}
    for raw_cb in cb_items:
        if raw_cb.get("id") in cb_ids_included:
            added_ids.add(raw_cb["id"])
            if raw_cb.get("cluster_id"):
                cluster_ids_in_brief.add(raw_cb["cluster_id"])

    brief_data["cross_border_bangladesh"] = bd_brief_items
    brief_data["cross_border_myanmar"] = mm_brief_items

    logger.info(f"Brief cross-border: {len(bd_brief_items)} Bangladesh, {len(mm_brief_items)} Myanmar")

    # 11. PATTERN INSIGHTS AND UPLOADS
    brief_data["pattern_insights"] = [
        {
            "region": p.get("region", ""),
            "detail": p.get("detail", p.get("pattern_type", "")),
            "event_count": p.get("event_count", 0),
            "escalation_risk": p.get("escalation_risk", "LOW"),
            "avg_priority_score": p.get("avg_priority_score", 0),
            "window_days": p.get("window_days", 7),
            "sample_titles": p.get("sample_titles", [])[:2],
        }
        for p in detected_patterns
        if p.get("escalation_risk") in ("CRITICAL", "HIGH", "MODERATE")
    ][:15]

    brief_data["uploaded_insights"] = [
        {
            "filename": doc.get("filename", ""),
            "ai_analysis": doc.get("ai_analysis", doc.get("content_summary", "")),
            "region": doc.get("region", ""),
            "uploaded_at": doc.get("uploaded_at", "")
        }
        for doc in uploaded_docs[:10]
    ]

    # 12. TRACK INCLUDED ITEM IDS
    # Expand with cluster siblings so next brief's previous_item_ids also excludes them.
    # This prevents non-primary cluster members from leaking into tomorrow's brief.
    if cluster_ids_in_brief:
        sibling_docs = await intelligence_col.find(
            {"cluster_id": {"$in": list(cluster_ids_in_brief)}, "id": {"$nin": list(added_ids)}},
            {"_id": 0, "id": 1}
        ).to_list(2000)
        sibling_count = 0
        for doc in sibling_docs:
            if doc.get("id"):
                added_ids.add(doc["id"])
                sibling_count += 1
        if sibling_count:
            logger.info(f"Brief: expanded included_item_ids by {sibling_count} cluster siblings from {len(cluster_ids_in_brief)} clusters")

    brief_data["included_item_ids"] = list(added_ids)

    # 12a. STORE EVENT FINGERPRINTS for next brief's inter-brief dedup
    # Collect titles from all news sections so tomorrow's brief can detect re-coverage
    _all_brief_items = (
        brief_data.get("key_developments", []) +
        brief_data.get("national_news", []) +
        brief_data.get("international_news", []) +
        brief_data.get("cross_border_bangladesh", []) +
        brief_data.get("cross_border_myanmar", [])
    )
    brief_data["event_fingerprints"] = [
        {"words": list(set(normalize_title(it.get("title", "")).split())),
         "entities": list(extract_key_entities(it.get("title", "")))}
        for it in _all_brief_items
        if it.get("title")
    ]

    # 12b. FAULTLINE TAGS (PAOI overlay) — enrich news items with faultline
    #      chips; RED in UI when the faultline belongs to a Priority Area.
    await attach_faultline_tags(brief_data.get("key_developments", []))
    await attach_faultline_tags(brief_data.get("national_news", []))
    await attach_faultline_tags(brief_data.get("international_news", []))
    await attach_faultline_tags(brief_data.get("cross_border_bangladesh", []))
    await attach_faultline_tags(brief_data.get("cross_border_myanmar", []))

    # 12c. SOCIAL MEDIA PULSE — sentiment for this brief's own window, not all-time
    from social_pulse import get_social_pulse_for_period
    brief_data["social_pulse"] = await get_social_pulse_for_period(db, cutoff_utc, window_end_stored)

    # 13. SAVE AND RETURN
    brief = DailyBrief(**brief_data)
    doc = brief.model_dump()
    doc.pop("twitter_highlights", None)
    # Persist fingerprints (not in DailyBrief schema; stored directly for next brief's dedup)
    doc["event_fingerprints"] = brief_data.get("event_fingerprints", [])
    doc["window_start"] = cutoff_utc
    doc["window_end"] = window_end_stored
    await briefs_col.replace_one({"date": date}, doc, upsert=True)

    logger.info(f"Brief generated: {len(key_developments)} NER developments, {len(brief_data.get('national_news', []))} national, {len(brief_data.get('international_news', []))} international, {len(brief_data.get('pattern_insights', []))} patterns, {len(added_ids)} items tracked")

    return doc


def generate_manual_brief(items, date):
    developments = []
    state_highlights = {}
    cross_border_items = []

    for item in items[:15]:
        sev = item.get('severity', 'medium').upper()
        developments.append(f"[{sev}] {item['title']}")
        state = item.get('state', '')
        if state and state not in state_highlights:
            state_highlights[state] = item.get('ai_summary', item['title'])
        if item.get('is_cross_border'):
            cross_border_items.append(item['title'])

    critical_count = sum(1 for i in items if i.get('severity') == 'critical')
    high_count = sum(1 for i in items if i.get('severity') == 'high')

    return {
        "id": str(uuid.uuid4()),
        "date": date,
        "key_developments": developments[:8],
        "state_highlights": state_highlights,
        "cross_border_insights": "; ".join(cross_border_items[:3]) if cross_border_items else "No significant cross-border developments reported in this period.",
        "analyst_summary": f"Intelligence summary for {date}: {len(items)} items monitored across NER. {critical_count} critical and {high_count} high-severity items require immediate attention. Continuous monitoring of cross-border activities and insurgent movements recommended.",
        "generated_at": datetime.now(timezone.utc).isoformat()
    }


# Scheduler wrapper
async def generate_scheduled_daily_brief():
    import pytz
    ist = pytz.timezone("Asia/Kolkata")
    now_ist = datetime.now(timezone.utc).astimezone(ist)
    date = now_ist.strftime("%Y-%m-%d")
    logger.info(f"=== SCHEDULED DAILY BRIEF GENERATION: {date} at {now_ist.strftime('%H:%M IST')} ===")
    try:
        brief = await generate_brief_for_date(date)
        dev_count = len(brief.get("key_developments", []))
        pattern_count = len(brief.get("pattern_insights", []))
        logger.info(f"Scheduled brief generated: {dev_count} developments, {pattern_count} pattern insights")
    except Exception as e:
        logger.error(f"Scheduled brief generation failed: {e}")
