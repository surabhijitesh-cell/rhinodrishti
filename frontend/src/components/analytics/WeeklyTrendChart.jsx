import { useMemo, useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { INK, METRICS, MUTED_INK, formatValue, metricLabel, metricValue } from "../../lib/activityAnalytics";
import { ChartPanel, PaperButton, SeriesLegend, WeekTooltip, weekAxisHeight, weekTick } from "./ChartPanel";

const TOP_USERS = 5; // same default lines as the PDF
const TOTAL = "total";

export default function WeeklyTrendChart({ data, metric, hours, onMetric, onOpenWeek }) {
  const [chosen, setChosen] = useState(null); // null = the default lines
  const { weeks } = data;
  const ranked = useMemo(
    () => data.users.filter((u) => metricValue(u.totals, metric, hours) > 0)
      .sort((a, b) => metricValue(b.totals, metric, hours) - metricValue(a.totals, metric, hours)),
    [data.users, metric, hours],
  );
  const visible = chosen || [TOTAL, ...ranked.slice(0, TOP_USERS).map((u) => u.username)];
  const isShown = (key) => visible.includes(key);
  const toggle = (key) => setChosen(isShown(key) ? visible.filter((k) => k !== key) : [...visible, key]);

  const rows = weeks.map((w, i) => ({
    start: w.start,
    total: metricValue(w.totals, metric, hours),
    ...Object.fromEntries(ranked.map((u) => [`u:${u.username}`, metricValue(u.weeks[i], metric, hours)])),
  }));
  const row = (point) => (
    <div key={point.dataKey} className="flex items-center gap-2">
      <span className="w-2.5 h-2.5 shrink-0" style={{ background: point.stroke }} />
      <span className="font-medium">{point.dataKey.slice(2)}</span>
      <span className="ml-auto pl-3">{formatValue(point.value, metric)}</span>
    </div>
  );
  const metricButtons = (
    <div className="flex flex-wrap" role="group" aria-label="Figure shown in this chart">
      {METRICS.map((m) => (
        <PaperButton key={m.value} active={metric === m.value} onClick={() => onMetric(m.value)}>
          {m.value === "training" ? "Training" : m.label}
        </PaperButton>
      ))}
    </div>
  );

  return (
    <ChartPanel
      title={`Weekly Trends: ${metricLabel(metric)}${metric === "hours" ? ` (${hours})` : ""}`} testId="trend-chart" controls={metricButtons}
      subtitle="Thick line: total of the users in this view. A gap means no data. Click a name to add or remove its line."
    >
      <ResponsiveContainer width="100%" height={340}>
        <LineChart data={rows} margin={{ top: 22, right: 16, left: 0, bottom: 0 }} style={{ cursor: "pointer" }} onClick={(e) => e?.activeLabel && onOpenWeek(e.activeLabel)}>
          <CartesianGrid vertical={false} stroke="#e3e2d6" />
          <XAxis dataKey="start" interval={0} height={weekAxisHeight(weeks)} tick={weekTick(weeks)} tickLine={false} axisLine={{ stroke: "#c9cbbd" }} padding={{ left: 24, right: 24 }} />
          <YAxis tick={{ fontSize: 11, fill: MUTED_INK }} tickFormatter={(v) => v.toLocaleString("en-US")} tickLine={false} axisLine={false} allowDecimals={metric === "hours"} width={48} />
          <Tooltip isAnimationActive={false} content={<WeekTooltip weeks={weeks} metric={metric} total={(w) => metricValue(w.totals, metric, hours)} renderRow={row} />} />
          {ranked.filter((u) => isShown(u.username)).map((u) => (
            <Line key={u.username} type="linear" dataKey={`u:${u.username}`} stroke={u.colour} strokeWidth={1.75} dot={{ r: 2.5, fill: u.colour }} isAnimationActive={false} />
          ))}
          {isShown(TOTAL) && <Line type="linear" dataKey="total" stroke={INK} strokeWidth={3.5} dot={{ r: 4, fill: INK }} isAnimationActive={false} />}
        </LineChart>
      </ResponsiveContainer>
      <SeriesLegend
        label="Show or hide lines in the trend chart" onToggle={toggle} isShown={isShown}
        series={[{ key: TOTAL, name: "Total", colour: INK }, ...ranked.map((u) => ({ key: u.username, name: u.username, colour: u.colour }))]}
      />
    </ChartPanel>
  );
}
