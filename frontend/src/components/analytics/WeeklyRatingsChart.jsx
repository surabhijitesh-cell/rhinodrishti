import { useMemo, useState } from "react";
import { Bar, CartesianGrid, ComposedChart, LabelList, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { INK, MUTED_INK, formatValue } from "../../lib/activityAnalytics";
import { ChartPanel, PaperButton, SeriesLegend, WeekTooltip, weekAxisHeight, weekTick } from "./ChartPanel";

function RatingRow({ point, user, weekTotal }) {
  return (
    <div className="flex items-center gap-2">
      <span className="w-2.5 h-2.5 shrink-0" style={{ background: user.colour }} />
      <span className="font-medium">{user.username}</span>
      <span style={{ color: MUTED_INK }}>{user.iod}</span>
      <span className="ml-auto pl-3">{formatValue(point.value, "ratings")} ({((point.value / weekTotal) * 100).toFixed(1)}%)</span>
    </div>
  );
}

export default function WeeklyRatingsChart({ data, onOpenWeek }) {
  const [hidden, setHidden] = useState([]);
  const [grouped, setGrouped] = useState(false);
  const { weeks } = data;
  const raters = useMemo(() => data.users.filter((u) => u.totals.ratings > 0), [data.users]);
  const shown = raters.filter((u) => !hidden.includes(u.username));

  const rows = weeks.map((w, i) => {
    const values = shown.map((u) => u.weeks[i]?.ratings ?? null);
    return {
      start: w.start,
      total: w.recording === "none" ? null : values.reduce((a, b) => a + (b || 0), 0),
      ...Object.fromEntries(shown.map((u, n) => [u.username, values[n]]).map(([name, v]) => [`u:${name}`, v])),
    };
  });
  const toggle = (name) => setHidden((h) => (h.includes(name) ? h.filter((n) => n !== name) : [...h, name]));
  const row = (point) => (
    <RatingRow
      key={point.dataKey} point={point} user={raters.find((u) => `u:${u.username}` === point.dataKey)}
      weekTotal={weeks.find((w) => w.start === point.payload.start).totals.ratings}
    />
  );
  const styleButtons = (
    <div className="flex">
      <PaperButton active={!grouped} onClick={() => setGrouped(false)}>Stacked</PaperButton>
      <PaperButton active={grouped} onClick={() => setGrouped(true)}>Grouped</PaperButton>
    </div>
  );

  return (
    <ChartPanel title="Weekly Ratings Contribution" testId="ratings-chart" controls={styleButtons} subtitle="Ratings per week, split by user. Click a week for its figures.">
      {raters.length === 0 ? (
        <p className="py-24 text-center text-sm" style={{ color: MUTED_INK }}>No ratings recorded for this selection.</p>
      ) : (
        <>
          <ResponsiveContainer width="100%" height={340}>
            <ComposedChart data={rows} margin={{ top: 22, right: 8, left: 0, bottom: 0 }} style={{ cursor: "pointer" }} onClick={(e) => e?.activeLabel && onOpenWeek(e.activeLabel)}>
              <CartesianGrid vertical={false} stroke="#e3e2d6" />
              <XAxis dataKey="start" interval={0} height={weekAxisHeight(weeks)} tick={weekTick(weeks)} tickLine={false} axisLine={{ stroke: "#c9cbbd" }} />
              <YAxis tick={{ fontSize: 11, fill: MUTED_INK }} tickFormatter={(v) => formatValue(v)} tickLine={false} axisLine={false} allowDecimals={false} width={48} />
              <Tooltip cursor={{ fill: "rgba(59,74,51,0.07)" }} isAnimationActive={false} content={<WeekTooltip weeks={weeks} metric="ratings" total={(w) => w.totals?.ratings} renderRow={row} />} />
              {shown.map((u) => (
                <Bar key={`${u.username}-${grouped}`} dataKey={`u:${u.username}`} stackId={grouped ? undefined : "all"} fill={u.colour} maxBarSize={64} isAnimationActive={false} />
              ))}
              {!grouped && (
                <Line dataKey="total" stroke="none" dot={false} activeDot={false} isAnimationActive={false}>
                  <LabelList dataKey="total" position="top" formatter={(v) => formatValue(v, "ratings")} style={{ fontSize: weeks.length > 13 ? 10 : 12, fontWeight: 700, fill: INK }} />
                </Line>
              )}
            </ComposedChart>
          </ResponsiveContainer>
          <SeriesLegend
            label="Show or hide users in the ratings chart" onToggle={toggle} isShown={(k) => !hidden.includes(k)}
            series={raters.map((u) => ({ key: u.username, name: u.username, colour: u.colour }))}
          />
          {shown.length < raters.length && !grouped && (
            <p className="text-[11px] mt-1" style={{ color: MUTED_INK }}>Totals above the bars cover only the users shown.</p>
          )}
        </>
      )}
    </ChartPanel>
  );
}
