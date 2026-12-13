import { Fragment, useEffect, useState } from "react";
import { AlertTriangle } from "lucide-react";
import { FLAG_TEXT, INK, MUTED_INK, formatValue, metricLabel, metricValue, weekDates, weekStatus } from "../../lib/activityAnalytics";
import { ChartPanel } from "./ChartPanel";

const HUES = { logins: [42, 127, 123], ratings: [92, 112, 45], hours: [62, 98, 150] };
const HEAT_METRICS = ["logins", "ratings", "hours"];
const SIDE_BY_SIDE_WEEKS = 10;
const WIDE = "(min-width: 1280px)";
const NO_DATA = { background: "repeating-linear-gradient(135deg,#ecebe4 0 4px,#f5f4ee 4px 8px)", color: "#71756a" };

const darker = (metric) => `rgb(${HUES[metric].map((c) => Math.round(c * 0.75)).join(",")})`;

function useWide() {
  const [wide, setWide] = useState(() => window.matchMedia(WIDE).matches);
  useEffect(() => {
    const mq = window.matchMedia(WIDE);
    const update = () => setWide(mq.matches);
    mq.addEventListener("change", update);
    return () => mq.removeEventListener("change", update);
  }, []);
  return wide;
}

function cellStyle(value, peak, metric) {
  if (value === null) return NO_DATA;
  if (value <= 0) return { background: "#ffffff", color: "#71756a" };
  const strength = 0.12 + 0.88 * Math.min(value / peak, 1);
  const rgb = HUES[metric].map((c) => Math.round(255 + (c - 255) * strength));
  return { background: `rgb(${rgb.join(",")})`, color: strength > 0.75 ? "#ffffff" : INK };
}

function HeatCell({ user, week, cell, metric, hours, peak, onHover }) {
  const value = metricValue(cell, metric, hours);
  const flags = metric === "hours" && hours === "reported" && cell ? cell.flags : [];
  const impossible = flags.includes("over_limit");
  const exact = value === null ? "No data" : `${formatValue(value, metric)} ${metricLabel(metric).toLowerCase()}`;
  const lines = [`${user.username} (${user.iod})`, weekDates(week), exact, ...flags.map((f) => FLAG_TEXT[f])];
  return (
    <td
      className={`relative text-center text-[11px] tabular-nums border border-[#e6e5da] h-7 px-0.5 ${impossible ? "font-bold" : ""}`}
      style={cellStyle(value, peak, metric)} aria-label={lines.join(", ")}
      onMouseEnter={(e) => onHover({ lines, box: e.currentTarget.getBoundingClientRect() })}
      onMouseLeave={() => onHover(null)}
    >
      {formatValue(value, metric)}
      {impossible && <AlertTriangle size={10} className="absolute top-0 right-0 text-[#8a4a00] bg-[#ffe3b8]" aria-hidden="true" />}
    </td>
  );
}

function HeatHead({ weeks, metrics, hours, onOpenWeek }) {
  return (
    <thead>
      <tr>
        <td />
        <td className="hidden lg:table-cell" />
        {metrics.map((m, n) => (
          <Fragment key={m}>
            {n > 0 && <td className="w-3" />}
            <th colSpan={weeks.length + 1} scope="colgroup" className="text-left text-sm uppercase tracking-wide pb-1" style={{ color: darker(m) }}>
              {metricLabel(m)}{m === "hours" ? ` (${hours})` : ""}
            </th>
          </Fragment>
        ))}
      </tr>
      <tr className="text-[10px] align-bottom">
        <th scope="col" className="text-left pr-2 sticky left-0 z-10 bg-[#faf9f4]">User</th>
        <th scope="col" className="hidden lg:table-cell text-left pr-2">IOD</th>
        {metrics.map((m, n) => (
          <Fragment key={m}>
            {n > 0 && <td className="w-3" />}
            {weeks.map((w) => (
              <th key={w.start} scope="col" className="font-medium px-0.5 pb-1">
                <button type="button" className="hover:underline leading-tight" onClick={() => onOpenWeek(w.start)} title={`Open ${weekDates(w)}`}>
                  {w.label.split("–").map((part, i, all) => <span key={part} className="block whitespace-nowrap">{part}{i < all.length - 1 ? "–" : ""}</span>)}
                  {weekStatus(w) && <span className="block italic" style={{ color: MUTED_INK }}>{weekStatus(w)}</span>}
                </button>
              </th>
            ))}
            <th scope="col" className="px-1 pb-1">Total</th>
          </Fragment>
        ))}
      </tr>
    </thead>
  );
}

function HeatTable({ data, metrics, hours, onOpenWeek, onHover }) {
  const { weeks, users } = data;
  const peaks = Object.fromEntries(metrics.map((m) => [
    m, Math.max(0, ...users.flatMap((u) => u.weeks.map((c) => metricValue(c, m, hours) || 0))) || 1,
  ]));
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-separate border-spacing-0" style={{ color: INK }}>
        <HeatHead weeks={weeks} metrics={metrics} hours={hours} onOpenWeek={onOpenWeek} />
        <tbody>
          {users.map((u) => (
            <tr key={u.username}>
              <th scope="row" className="text-left text-xs font-semibold pr-2 whitespace-nowrap sticky left-0 z-10 bg-[#faf9f4]">
                <span className="inline-block w-2.5 h-2.5 mr-1.5" style={{ background: u.colour }} aria-hidden="true" />{u.username}
              </th>
              <td className="hidden lg:table-cell text-[10px] pr-2 whitespace-nowrap" style={{ color: MUTED_INK }}>{u.iod}</td>
              {metrics.map((m, n) => (
                <Fragment key={m}>
                  {n > 0 && <td className="w-3" />}
                  {weeks.map((w, i) => (
                    <HeatCell key={w.start} user={u} week={w} cell={u.weeks[i]} metric={m} hours={hours} peak={peaks[m]} onHover={onHover} />
                  ))}
                  <td className="text-center text-[11px] font-bold tabular-nums px-1">{formatValue(metricValue(u.totals, m, hours), m)}</td>
                </Fragment>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function HeatKey() {
  const box = "w-5 h-3.5 border border-[#c9cbbd] inline-block";
  return (
    <div className="flex flex-wrap gap-x-5 gap-y-1 mt-3 text-[11px]" style={{ color: MUTED_INK }}>
      <span className="inline-flex items-center gap-1.5"><span className={box} style={NO_DATA} /> No data: the account or the recording did not exist</span>
      <span className="inline-flex items-center gap-1.5"><span className={`${box} bg-white text-center leading-3`}>0</span> Account existed but was not used</span>
      <span className="inline-flex items-center gap-1.5"><AlertTriangle size={12} className="text-[#8a4a00]" /> Impossible figure, see the data quality notes</span>
    </div>
  );
}

export default function ActivityHeatmaps({ data, hours, controls, onOpenWeek }) {
  const [hover, setHover] = useState(null);
  const wide = useWide();
  const groups = wide && data.weeks.length <= SIDE_BY_SIDE_WEEKS ? [HEAT_METRICS] : HEAT_METRICS.map((m) => [m]);
  return (
    <ChartPanel title="User Activity by Week" subtitle="Darker means more. Click a week for its figures." controls={controls} testId="activity-heatmaps">
      <div className="space-y-5">
        {groups.map((g) => <HeatTable key={g.join()} data={data} metrics={g} hours={hours} onOpenWeek={onOpenWeek} onHover={setHover} />)}
      </div>
      <HeatKey />
      {hover && (
        <div
          role="tooltip" className="fixed z-50 pointer-events-none bg-white border border-[#c9cbbd] shadow-md px-2.5 py-1.5 text-xs max-w-[260px]"
          style={{ color: INK, top: hover.box.bottom + 6, left: Math.min(hover.box.left, window.innerWidth - 270) }}
        >
          {hover.lines.map((l, i) => <div key={l} className={i === 0 ? "font-semibold" : ""}>{l}</div>)}
        </div>
      )}
    </ChartPanel>
  );
}
