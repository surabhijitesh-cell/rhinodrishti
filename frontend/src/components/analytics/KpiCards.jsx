import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";
import { formatValue, metricValue } from "../../lib/activityAnalytics";

function Change({ now, before, neutral }) {
  if (now === before) return <span className="inline-flex items-center gap-1"><Minus size={12} /> No change</span>;
  if (!before) return <span>None in earlier period</span>;
  const pct = ((now - before) / before) * 100;
  const Icon = pct > 0 ? ArrowUpRight : ArrowDownRight;
  const tone = neutral ? "" : pct > 0 ? "text-emerald-500" : "text-red-500";
  return <span className={`inline-flex items-center gap-1 ${tone}`}><Icon size={12} /> {pct > 0 ? "+" : ""}{pct.toFixed(1)}% vs earlier period</span>;
}

export default function KpiCards({ data, hours }) {
  const { kpis, comparison } = data;
  const cards = [
    ["Active users", "active_users"], ["Logins", "logins"], ["Ratings", "ratings"],
    [`${hours === "corrected" ? "Corrected" : "Reported"} active hours`, "hours"],
    ["Uploads", "uploads"], ["Training activities", "training"],
  ];
  return (
    <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3" data-testid="kpi-cards">
      {cards.map(([label, key]) => (
        <div key={key} className="border border-border border-l-2 border-l-primary bg-card p-3" data-testid={`kpi-${key}`}>
          <p className="text-[10px] uppercase tracking-wider text-muted-foreground font-mono">{label}</p>
          <p className="text-3xl font-bold font-['Barlow_Condensed'] tabular-nums">{formatValue(metricValue(kpis, key, hours), key)}</p>
          {comparison && (
            <p className="text-[11px] text-muted-foreground" title={`Earlier period: ${comparison.period}`}>
              {/* Longer logged-in time is not better or worse, so hours stay neutral. */}
              {comparison.available
                ? <Change now={metricValue(kpis, key, hours)} before={metricValue(comparison.kpis, key, hours)} neutral={key === "hours"} />
                : "No like-for-like earlier period"}
            </p>
          )}
        </div>
      ))}
    </div>
  );
}
