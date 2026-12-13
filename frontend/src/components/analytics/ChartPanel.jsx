import { INK, MUTED_INK, PAPER, formatValue, weekDates, weekStatus } from "../../lib/activityAnalytics";

const CROWDED_WEEKS = 8;
const FOCUS = "focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#2A7F7B]";

export function ChartPanel({ title, subtitle, controls, children, testId }) {
  return (
    <section className="p-4 border border-border min-w-0" style={{ background: PAPER, color: INK }} data-testid={testId} aria-label={title}>
      <div className="flex flex-wrap items-start justify-between gap-2 mb-3">
        <div>
          <h2 className="text-lg font-semibold uppercase tracking-wide leading-tight">{title}</h2>
          {subtitle && <p className="text-xs" style={{ color: MUTED_INK }}>{subtitle}</p>}
        </div>
        {controls}
      </div>
      {children}
    </section>
  );
}

export function PaperButton({ active, ...props }) {
  return (
    <button
      type="button"
      aria-pressed={active}
      className={`px-2 py-1 text-[11px] font-medium border ${FOCUS} ${
        active ? "bg-[#3b4a33] border-[#3b4a33] text-white" : "bg-transparent border-[#c9cbbd] hover:bg-[#eceade]"}`}
      {...props}
    />
  );
}

/** Legend names double as show/hide switches. */
export function SeriesLegend({ series, isShown, onToggle, label }) {
  return (
    <div className="flex flex-wrap gap-1 mt-2" role="group" aria-label={label}>
      {series.map((s) => {
        const shown = isShown(s.key);
        return (
          <button
            key={s.key} type="button" aria-pressed={shown} onClick={() => onToggle(s.key)}
            title={`${shown ? "Hide" : "Show"} ${s.name}`}
            className={`inline-flex items-center gap-1.5 px-1.5 py-0.5 text-xs hover:bg-[#eceade] ${FOCUS} ${shown ? "" : "opacity-50"}`}
          >
            <span className="w-3 h-3 shrink-0" style={{ background: s.colour }} aria-hidden="true" />
            {s.name}
          </button>
        );
      })}
    </div>
  );
}

/** Week name with its status ("partial week", "no data"); slanted when there are many weeks. */
export function weekTick(weeks) {
  return function WeekTick({ x, y, payload }) {
    const week = weeks.find((w) => w.start === payload.value);
    if (!week) return null;
    const status = weekStatus(week);
    if (weeks.length > CROWDED_WEEKS) {
      return (
        <text x={x} y={y} transform={`rotate(-45,${x},${y})`} textAnchor="end" dy={6} fontSize={10.5} fill={INK}>
          {week.label}{status ? ` (${status})` : ""}
        </text>
      );
    }
    const [from, to] = week.label.split("–");
    return (
      <text x={x} y={y} textAnchor="middle" fontSize={11} fill={INK}>
        <tspan x={x} dy={12}>{to ? `${from}–` : from}</tspan>
        {to && <tspan x={x} dy={13}>{to}</tspan>}
        {status && <tspan x={x} dy={13} fontSize={10} fontStyle="italic" fill={MUTED_INK}>{status}</tspan>}
      </text>
    );
  };
}

export const weekAxisHeight = (weeks) => (weeks.length > CROWDED_WEEKS ? 96 : 46);

export function WeekTooltip({ active, label, payload, weeks, metric, renderRow, total }) {
  const week = weeks.find((w) => w.start === label);
  if (!active || !week) return null;
  const rows = (payload || []).filter((p) => p.dataKey !== "total" && p.value).sort((a, b) => b.value - a.value);
  return (
    <div className="bg-white border border-[#c9cbbd] shadow-md px-3 py-2 text-xs max-w-xs" style={{ color: INK }}>
      <div className="font-semibold">{weekDates(week)}</div>
      {week.recording === "none" ? <div className="italic">No data recorded</div> : (
        <>
          <div className="mb-1" style={{ color: MUTED_INK }}>Total: {formatValue(total(week), metric)}</div>
          {rows.map(renderRow)}
        </>
      )}
    </div>
  );
}
