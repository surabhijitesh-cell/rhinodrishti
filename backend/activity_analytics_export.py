"""CSV and A3 landscape PDF of the User Activity Analytics payload (activity_analytics.py).
Both print the payload's own numbers; nothing is recalculated here."""
import csv
import io
from datetime import date, datetime

from fpdf import FPDF

from brief_pdf_style import ascii_safe
from brief_periods import IST

CSV_COLUMNS = [
    "week_start", "week_end", "username", "iod", "logins", "active_minutes", "active_hours",
    "corrected_active_minutes", "corrected_active_hours", "ratings", "uploads", "training_activities",
    "data_quality_flag",
]
FLAG_TEXT = {
    "over_limit": "Reported active time exceeds the hours available",
    "overlap": "Includes overlapping logins or time outside the week",
}
METRIC_LABELS = {"logins": "Logins", "ratings": "Ratings", "hours": "Active hours",
                 "uploads": "Uploads", "training": "Training activities"}


def _csv_text(value: str) -> str:
    """Stop a spreadsheet treating a name that starts like a formula as one."""
    return f"'{value}" if value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


def _quality_flag(cell, week: dict) -> str:
    if cell is None:
        return "No data (account or recording did not exist)"
    parts = [FLAG_TEXT[f] for f in cell["flags"]]
    if week["recording"] == "partial":
        parts.append("Recording began during this week")
    if not week["complete"]:
        parts.append("Partial week")
    return "; ".join(parts) or "OK"


def render_csv(payload: dict) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(CSV_COLUMNS)
    for i, week in enumerate(payload["weeks"]):
        for user in payload["users"]:
            c = user["weeks"][i]
            figures = [""] * 8 if c is None else [
                c["logins"], c["reported_minutes"], round(c["reported_minutes"] / 60, 2),
                c["corrected_minutes"], round(c["corrected_minutes"] / 60, 2),
                c["ratings"], c["uploads"], c["training"],
            ]
            writer.writerow([week["start"], week["end"], _csv_text(user["username"]), user["iod"],
                             *figures, _quality_flag(c, week)])
    return "﻿" + out.getvalue()  # the mark makes Excel read it as UTF-8


# ── PDF ──────────────────────────────────────────────────────────────────────
PAGE_W, PAGE_H, MARGIN = 420, 297, 10
BODY_TOP, BODY_BOTTOM = 27, PAGE_H - 13
INNER_W = PAGE_W - 2 * MARGIN
DARK, LIME, OLIVE = (30, 35, 25), (180, 220, 80), (110, 130, 60)
PAPER, INK, MUTED, GRID = (250, 249, 244), (40, 48, 38), (105, 112, 100), (222, 222, 212)
AMBER = (190, 110, 20)
HEAT_HUES = {"logins": (42, 127, 123), "ratings": (92, 112, 45), "hours": (62, 98, 150)}
NAME_W, ROW_H, HEAT_HEAD = 35, 5.2, 13
SIDE_BY_SIDE_WEEKS = 10   # more than this and each heatmap needs the full width
WEEKS_PER_PAGE = 26


def _rgb(hex_colour: str) -> tuple:
    return tuple(int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))


def _fmt_day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%b %Y}"


def metric_value(cell, metric: str, hours: str):
    """The number shown for a metric, in hours for active time; None when missing."""
    if cell is None:
        return None
    return cell[f"{hours}_minutes"] / 60 if metric == "hours" else cell[metric]


def _fmt(value, metric: str) -> str:
    if value is None:
        return "-"
    return f"{value:,.1f}" if metric == "hours" else f"{value:,}"


def nice_ceiling(value: float) -> float:
    """Round up to a clean axis maximum that divides into five steps."""
    if value <= 5:
        return 5
    magnitude = 10 ** (len(str(int(value))) - 1)
    for step in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if value <= step * magnitude:
            return step * magnitude
    return 10 * magnitude


class AnalyticsPDF(FPDF):
    def __init__(self, payload: dict):
        super().__init__(orientation="L", unit="mm", format="A3")
        self.payload = payload
        self.set_margins(MARGIN, MARGIN, MARGIN)
        self.c_margin = 0
        self.set_auto_page_break(False)
        self.alias_nb_pages()
        self.set_title("Rhino Drishti - User Activity Analytics")
        self.add_page()
        self.set_y(BODY_TOP)

    def label(self, x, y, w, text, size=8, style="", colour=INK, align="L", h=4):
        self.set_font("Helvetica", style, size)
        self.set_text_color(*colour)
        self.set_xy(x, y)
        self.cell(w, h, ascii_safe(text), align=align)

    def fitted(self, x, y, w, text, size=8, **kw):
        """One line, cut with dots if it is wider than w."""
        text = ascii_safe(text)
        self.set_font("Helvetica", kw.get("style", ""), size)
        if self.get_string_width(text) > w - 1:
            while text and self.get_string_width(text + "..") > w - 1:
                text = text[:-1]
            text += ".."
        self.label(x, y, w, text, size, **kw)

    def header(self):
        p = self.payload["period"]
        self.set_fill_color(*DARK)
        self.rect(0, 0, PAGE_W, 23, "F")
        self.label(MARGIN, 4, 200, "RHINO DRISHTI", 19, "B", LIME, h=8)
        self.label(MARGIN, 13, 200, "USER ACTIVITY ANALYTICS", 11, "", (225, 230, 215), h=5)
        x, w = PAGE_W - MARGIN - 200, 200
        self.label(x, 3.5, w, f"Reporting Period: {_fmt_day(p['start'])} - {_fmt_day(p['end'])}", 11, "B",
                   (240, 243, 232), "R", 6)
        self.label(x, 10, w, "Classification: RESTRICTED", 10, "B", LIME, "R", 5)
        self.label(x, 15.5, w, _filter_line(self.payload), 8, "", (190, 198, 180), "R")

    def footer(self):
        p = self.payload["period"]
        made = datetime.fromisoformat(self.payload["generated_at"]).astimezone(IST)
        self.set_fill_color(*DARK)
        self.rect(0, PAGE_H - 10, PAGE_W, 10, "F")
        self.label(MARGIN, PAGE_H - 7, 250,
                   f"Generated {made.day} {made:%b %Y, %H:%M} IST   |   {p['completed_weeks']} completed weeks   |   "
                   f"Page {self.page_no()} of {{nb}}", 8, "", (200, 208, 190))
        self.label(PAGE_W - MARGIN - 100, PAGE_H - 7, 100, "RESTRICTED", 9, "B", LIME, "R")

    def new_page(self):
        self.add_page()
        self.set_y(BODY_TOP)

    def need(self, height):
        if self.get_y() + height > BODY_BOTTOM:
            self.new_page()


def _filter_line(payload: dict) -> str:
    f = payload["filters"]
    users = ", ".join(f["users"][:4]) + (f" and {len(f['users']) - 4} more" if len(f["users"]) > 4 else "")
    sort = {"hours": "active hours"}.get(f["sort"], f["sort"])
    return (f"IOD: {f['iod'] or 'All'}   |   Users: {users or 'All'}   |   Active hours: {f['hours']}   |   "
            f"Sorted by: {sort}")


def _change(now: float, before: float) -> tuple[str, int]:
    if before == now:
        return "No change", 0
    if not before:
        return "None in earlier period", 0
    pct = (now - before) / before * 100
    return f"{pct:+.1f}% vs earlier period", 1 if pct > 0 else -1


def _draw_kpis(pdf: AnalyticsPDF):
    payload = pdf.payload
    kpis, comparison, hours = payload["kpis"], payload["comparison"], payload["filters"]["hours"]
    cards = [("Active users", "active_users", "count"), ("Logins", "logins", "count"),
             ("Ratings", "ratings", "count"), (f"{hours.title()} active hours", f"{hours}_minutes", "hours"),
             ("Uploads", "uploads", "count"), ("Training activities", "training", "count")]
    gap, y = 4, pdf.get_y()
    w = (INNER_W - gap * 5) / 6
    for i, (name, key, kind) in enumerate(cards):
        x = MARGIN + i * (w + gap)
        pdf.set_fill_color(*PAPER)
        pdf.rect(x, y, w, 19, "F")
        pdf.set_fill_color(*OLIVE)
        pdf.rect(x, y, 1.2, 19, "F")
        value = kpis[key] / 60 if kind == "hours" else kpis[key]
        pdf.label(x + 4, y + 1.5, w - 6, name.upper(), 8, "B", MUTED)
        pdf.label(x + 4, y + 5.5, w - 6, f"{value:,.1f}" if kind == "hours" else f"{value:,}", 18, "B", INK, h=8)
        if comparison and comparison["available"]:
            text, sign = _change(kpis[key], comparison["kpis"][key])
            # Longer logged-in time is not better or worse, so hours stay neutral.
            colour = MUTED if sign == 0 or kind == "hours" else (50, 120, 70) if sign > 0 else (170, 70, 50)
            pdf.label(x + 4, y + 14, w - 6, text, 7.5, "", colour)
        elif comparison:
            pdf.label(x + 4, y + 14, w - 6, "No like-for-like earlier period", 7.5, "", MUTED)
    pdf.set_y(y + 22)


def _draw_axes(pdf, x, y, w, h, top, metric):
    for i in range(6):
        gy = y + h - h * i / 5
        pdf.set_draw_color(*GRID)
        pdf.set_line_width(0.15)
        pdf.line(x, gy, x + w, gy)
        tick = top * i / 5
        pdf.label(x - 15, gy - 2, 14, f"{tick:,.0f}" if top >= 5 else f"{tick:,.1f}", 7.5, "", MUTED, "R")


def _week_labels(pdf, weeks, x, y, slot):
    """Week names under a chart, on two lines when they would not fit on one; every other week when very narrow."""
    step = 1 if slot >= 10 else 2
    for i, week in enumerate(weeks):
        if i % step:
            continue
        text = ascii_safe(week["label"]) + ("" if week["complete"] else " *")
        pdf.set_font("Helvetica", "", 7.5)
        lines = [text] if pdf.get_string_width(text) < slot - 1 else text.replace("-", "-\n", 1).split("\n")
        size = 7.5 if slot >= 13 else 6.5
        for n, line in enumerate(lines):
            pdf.label(x + (i + 0.5 - step / 2) * slot, y + n * 3.2, slot * step, line, size, "", INK, "C", 3.2)


def _panel(pdf, x, y, w, h, title, subtitle=""):
    pdf.set_fill_color(*PAPER)
    pdf.rect(x, y, w, h, "F")
    pdf.label(x + 4, y + 2.5, w - 8, title, 11, "B", INK, h=5)
    if subtitle:
        pdf.label(x + 4, y + 7.5, w - 8, subtitle, 7.5, "", MUTED)


def _legend_rows(pdf, entries, width):
    """Split (colour, name) pairs into rows that fit the width."""
    pdf.set_font("Helvetica", "", 8)
    rows, used = [[]], 0
    for colour, name in entries:
        w = pdf.get_string_width(ascii_safe(name)) + 9
        if used + w > width and rows[-1]:
            rows.append([])
            used = 0
        rows[-1].append((colour, name, w))
        used += w
    return rows


def _draw_legend(pdf, rows, x, y):
    for r, row in enumerate(rows):
        cx = x
        for colour, name, w in row:
            pdf.set_fill_color(*_rgb(colour))
            pdf.rect(cx, y + r * 4.6 + 0.7, 2.8, 2.8, "F")
            pdf.label(cx + 3.6, y + r * 4.6, w, name, 8)
            cx += w


LEGEND_USERS = 12


def _draw_ratings_chart(pdf, x, y, w, h):
    payload = pdf.payload
    weeks = payload["weeks"]
    raters = [u for u in payload["users"] if u["totals"]["ratings"]]
    _panel(pdf, x, y, w, h, "WEEKLY RATINGS CONTRIBUTION", "Ratings per week, split by user. Total above each bar.")
    ranked = sorted(raters, key=lambda u: -u["totals"]["ratings"])
    names = [(u["colour"], u["username"]) for u in ranked[:LEGEND_USERS]]
    if len(ranked) > LEGEND_USERS:
        names.append(("#9A9D90", f"{len(ranked) - LEGEND_USERS} more, colours as in the user table"))
    legend = _legend_rows(pdf, names, w - 8)
    px, py, pw, ph = x + 18, y + 18, w - 22, h - 31 - 4.6 * len(legend)
    totals = [wk["totals"]["ratings"] if wk["totals"] else None for wk in weeks]
    top = nice_ceiling(max([t for t in totals if t] or [0]))
    _draw_axes(pdf, px, py, pw, ph, top, "ratings")
    slot = pw / len(weeks)
    bar = min(slot * 0.62, 24)
    for i, total in enumerate(totals):
        bx, base = px + i * slot + (slot - bar) / 2, py + ph
        if total is None:
            pdf.label(px + i * slot, base - 5, slot, "No data" if slot >= 10 else "-", 7, "I", MUTED, "C")
            continue
        for u in raters:
            cell = u["weeks"][i]
            if cell and cell["ratings"]:
                seg = cell["ratings"] / top * ph
                base -= seg
                pdf.set_fill_color(*_rgb(u["colour"]))
                pdf.rect(bx, base, bar, seg, "F")
        pdf.label(px + i * slot, base - 4.2, slot, f"{total:,}", 8.5 if slot >= 10 else 6, "B", INK, "C")
    _week_labels(pdf, weeks, px, py + ph + 1.5, slot)
    _draw_legend(pdf, legend, x + 4, y + h - 2 - 4.6 * len(legend))


def _trend_line(pdf, points, colour, width, radius):
    pdf.set_draw_color(*colour)
    pdf.set_fill_color(*colour)
    pdf.set_line_width(width)
    for a, b in zip(points, points[1:]):
        if a and b:  # a missing week breaks the line instead of dropping to zero
            pdf.line(*a, *b)
    for p in points:
        if p:
            pdf.circle(p[0], p[1], radius, "F")


def _draw_trend_chart(pdf, x, y, w, h, metric):
    payload, hours = pdf.payload, pdf.payload["filters"]["hours"]
    weeks = payload["weeks"]
    name = f"{METRIC_LABELS[metric]}{f' ({hours})' if metric == 'hours' else ''}"
    _panel(pdf, x, y, w, h, f"WEEKLY TRENDS: {name.upper()}", "Thick line: total. Thin lines: the five largest users.")
    key = f"{hours}_minutes" if metric == "hours" else metric
    top_users = sorted((u for u in payload["users"] if u["totals"][key]), key=lambda u: -u["totals"][key])[:5]
    legend = _legend_rows(pdf, [("#1E2319", "Total")] + [(u["colour"], u["username"]) for u in top_users], w - 8)
    px, py, pw, ph = x + 18, y + 18, w - 22, h - 31 - 4.6 * len(legend)
    totals = [metric_value(wk["totals"], metric, hours) for wk in weeks]
    top = nice_ceiling(max([t for t in totals if t] or [0]))
    _draw_axes(pdf, px, py, pw, ph, top, metric)
    slot = pw / len(weeks)

    def points(values):
        return [None if v is None else (px + (i + 0.5) * slot, py + ph - v / top * ph) for i, v in enumerate(values)]

    for u in top_users:
        _trend_line(pdf, points([metric_value(c, metric, hours) for c in u["weeks"]]), _rgb(u["colour"]), 0.4, 0.7)
    total_points = points(totals)
    _trend_line(pdf, total_points, DARK, 0.9, 1.2)
    for i, (p, v) in enumerate(zip(total_points, totals)):
        if p:
            pdf.label(px + i * slot, p[1] - 6, slot, _fmt(v, metric), 8.5 if slot >= 10 else 6, "B", INK, "C")
        else:
            pdf.label(px + i * slot, py + ph - 5, slot, "No data" if slot >= 10 else "-", 7, "I", MUTED, "C")
    _week_labels(pdf, weeks, px, py + ph + 1.5, slot)
    _draw_legend(pdf, legend, x + 4, y + h - 2 - 4.6 * len(legend))


def _draw_charts(pdf, metric):
    wide = len(pdf.payload["weeks"]) > 13
    if wide:
        h = (BODY_BOTTOM - pdf.get_y() - 4) / 2
        y = pdf.get_y()
        _draw_ratings_chart(pdf, MARGIN, y, INNER_W, h)
        _draw_trend_chart(pdf, MARGIN, y + h + 4, INNER_W, h, metric)
        pdf.set_y(BODY_BOTTOM)
        return
    w, y = (INNER_W - 4) / 2, pdf.get_y()
    # Taller charts when the rest of the page leaves room, so one page is filled evenly.
    rest = HEAT_HEAD + ROW_H * len(pdf.payload["users"]) + 12 + _words_height(pdf)
    h = min(max(BODY_BOTTOM - y - rest, 82), 120) if len(pdf.payload["weeks"]) <= SIDE_BY_SIDE_WEEKS else 110
    _draw_ratings_chart(pdf, MARGIN, y, w, h)
    _draw_trend_chart(pdf, MARGIN + w + 4, y, w, h, metric)
    pdf.set_y(y + h + 3)


def _heat_cell(pdf, x, y, w, value, peak, metric, flagged):
    hue = HEAT_HUES[metric]
    if value is None:
        pdf.set_fill_color(236, 236, 232)
        pdf.rect(x, y, w, ROW_H, "F")
        pdf.label(x, y + 0.6, w, "-", 8, "", (150, 150, 145), "C")
        return
    strength = 0 if value <= 0 else 0.12 + 0.88 * min(value / peak, 1)
    shade = tuple(round(255 + (c - 255) * strength) for c in hue)
    pdf.set_fill_color(*shade)
    pdf.set_draw_color(225, 225, 218)
    pdf.set_line_width(0.1)
    pdf.rect(x, y, w, ROW_H, "DF")
    ink = (255, 255, 255) if strength > 0.75 else INK if value else (150, 150, 145)
    text = f"{value:,.0f}" if metric == "hours" and w < 9 else _fmt(value, metric)
    pdf.label(x, y + 0.6, w, text, 8 if w >= 9 else 6.5, "B" if flagged else "", ink, "C")
    if flagged:
        _warning_mark(pdf, x + w - 2.7, y + 0.5)


def _warning_mark(pdf, x, y):
    pdf.set_fill_color(*AMBER)
    pdf.set_draw_color(255, 255, 255)
    pdf.set_line_width(0.15)
    pdf.polygon([(x, y + 2.1), (x + 1.2, y), (x + 2.4, y + 2.1)], style="DF")


def _draw_heatmap(pdf, x, y, w, metric, users, week_range, peak):
    """One metric's grid: week headings, one row per user, totals row."""
    weeks, hours = pdf.payload["weeks"], pdf.payload["filters"]["hours"]
    title = "ACTIVE HOURS (" + hours.upper() + ")" if metric == "hours" else METRIC_LABELS[metric].upper()
    pdf.label(x, y, w, title, 10, "B", _darker(HEAT_HUES[metric]))
    slot = w / (len(week_range) + 1)
    for n, i in enumerate(week_range):
        _week_labels(pdf, [weeks[i]], x + n * slot, y + 5, slot)
    pdf.label(x + len(week_range) * slot, y + 5, slot, "Total", 7.5, "B", INK, "C", 3.2)
    top = y + HEAT_HEAD
    for r, user in enumerate(users):
        ry = top + r * ROW_H
        for n, i in enumerate(week_range):
            cell = user["weeks"][i]
            flagged = metric == "hours" and hours == "reported" and bool(cell) and "over_limit" in cell["flags"]
            _heat_cell(pdf, x + n * slot, ry, slot, metric_value(cell, metric, hours), peak, metric, flagged)
        total = _fmt(metric_value(user["totals"], metric, hours), metric)
        pdf.label(x + len(week_range) * slot, ry + 0.6, slot, total, 8 if slot >= 11 else 7, "B", INK, "C")


def _darker(colour):
    return tuple(round(c * 0.75) for c in colour)


def _draw_names(pdf, users, y):
    pdf.label(MARGIN + 3.6, y + 5, 20, "User", 7.5, "B", INK, h=3.2)
    pdf.label(MARGIN + NAME_W - 9, y + 5, 10, "IOD", 7.5, "B", INK, h=3.2)
    for r, user in enumerate(users):
        ry = y + HEAT_HEAD + r * ROW_H
        pdf.set_fill_color(*_rgb(user["colour"]))
        pdf.rect(MARGIN, ry + 1.2, 2.4, 2.4, "F")
        pdf.fitted(MARGIN + 3.6, ry + 0.6, NAME_W - 13, user["username"], 8, style="B")
        pdf.fitted(MARGIN + NAME_W - 9, ry + 0.6, 11, user["iod"].replace("IOD-", ""), 7, colour=MUTED)


def _draw_heatmaps(pdf):
    payload, hours = pdf.payload, pdf.payload["filters"]["hours"]
    users, count = payload["users"], len(payload["weeks"])
    metrics = ("logins", "ratings", "hours")
    peaks = {m: max([metric_value(c, m, hours) or 0 for u in users for c in u["weeks"]] or [0]) or 1 for m in metrics}
    chunks = [range(s, min(s + WEEKS_PER_PAGE, count)) for s in range(0, count, WEEKS_PER_PAGE)]
    groups = [metrics] if count <= SIDE_BY_SIDE_WEEKS else [(m,) for m in metrics]
    for group in groups:
        for week_range in chunks:
            _draw_heatmap_rows(pdf, group, week_range, users, peaks)
    pdf.label(MARGIN, pdf.get_y(), INNER_W, "Dash = no data (the account or the recording did not exist). 0 = the "
              "account existed but was not used. Triangle = impossible figure, see notes. * = partial week.",
              7.5, "I", MUTED)
    pdf.set_y(pdf.get_y() + 6)


def _draw_heatmap_rows(pdf, group, week_range, users, peaks):
    gap = 5
    w = (INNER_W - NAME_W - gap * len(group)) / len(group)
    start = 0
    while start < len(users):
        pdf.need(HEAT_HEAD + ROW_H * min(6, len(users) - start) + 5)
        y = pdf.get_y()
        fit = max(1, int((BODY_BOTTOM - y - HEAT_HEAD - 5) / ROW_H))
        page_users = users[start:start + fit]
        _draw_names(pdf, page_users, y)
        for n, metric in enumerate(group):
            _draw_heatmap(pdf, MARGIN + NAME_W + gap + n * (w + gap), y, w, metric,
                          page_users, week_range, peaks[metric])
        pdf.set_y(y + HEAT_HEAD + len(page_users) * ROW_H + (4 if len(group) == 1 else 1.5))
        start += fit


def _text_block(pdf, x, y, w, title, lines, measure=False) -> float:
    """Bulleted lines under a heading; returns the height used."""
    height = 6.5
    if not measure:
        pdf.label(x, y, w, title, 10, "B", _darker(OLIVE), h=5)
    pdf.set_font("Helvetica", "", 8.5)
    for line in lines:
        text = ascii_safe(line)
        wrapped = pdf.multi_cell(w - 4, 4.1, text, dry_run=True, output="LINES")
        if not measure:
            pdf.set_fill_color(*OLIVE)
            pdf.rect(x, y + height + 1.4, 1.3, 1.3, "F")
            pdf.set_xy(x + 3.5, y + height)
            pdf.set_text_color(*INK)
            pdf.multi_cell(w - 4, 4.1, text, align="L")
        height += 4.1 * len(wrapped) + 0.8
    return height


WORDS_W = (INNER_W - 8) / 2


def _word_blocks(payload):
    return [("KEY USAGE OBSERVATIONS", payload["observations"] or ["Not enough recorded activity for observations."]),
            ("DATA QUALITY NOTES", payload["notes"])]


def _words_height(pdf) -> float:
    return max(_text_block(pdf, 0, 0, WORDS_W, t, lines, measure=True) for t, lines in _word_blocks(pdf.payload))


def _draw_words(pdf):
    pdf.need(_words_height(pdf))
    y = pdf.get_y()
    for i, (title, lines) in enumerate(_word_blocks(pdf.payload)):
        _text_block(pdf, MARGIN + i * (WORDS_W + 8), y, WORDS_W, title, lines)


def render_pdf(payload: dict, metric: str = "logins") -> bytes:
    pdf = AnalyticsPDF(payload)
    _draw_kpis(pdf)
    if payload["users"]:
        _draw_charts(pdf, metric)
        _draw_heatmaps(pdf)
    else:
        pdf.label(MARGIN, pdf.get_y() + 10, INNER_W, "No user activity recorded for this selection.", 12, "B", MUTED, "C")
        pdf.set_y(pdf.get_y() + 24)
    _draw_words(pdf)
    return bytes(pdf.output())
