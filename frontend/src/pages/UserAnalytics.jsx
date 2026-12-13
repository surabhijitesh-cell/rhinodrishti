import { useCallback, useEffect, useRef, useState } from "react";
import axios from "axios";
import { toast } from "sonner";
import LoadError from "../components/LoadError";
import { Skeleton } from "../components/ui/skeleton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "../components/ui/select";
import ActivityHeatmaps from "../components/analytics/ActivityHeatmaps";
import AnalyticsControls from "../components/analytics/AnalyticsControls";
import KpiCards from "../components/analytics/KpiCards";
import WeekDetail from "../components/analytics/WeekDetail";
import WeeklyRatingsChart from "../components/analytics/WeeklyRatingsChart";
import WeeklyTrendChart from "../components/analytics/WeeklyTrendChart";
import { DEFAULT_FILTERS, buildQuery, formatDay, periodProblem } from "../lib/activityAnalytics";
import { downloadPdf } from "../lib/downloadPdf";
import { formatIST } from "../lib/time";

const NO_OPTIONS = { iods: [], users: [] };
const SORTS = [["ratings", "Total ratings"], ["logins", "Total logins"], ["hours", "Active time"], ["username", "Username"]];
const FILE_TYPES = { pdf: "application/pdf", csv: "text/csv" };

function LoadingView() {
  return (
    <div className="space-y-4" aria-busy="true" aria-label="Loading user activity" data-testid="analytics-loading">
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">{[0, 1, 2, 3, 4, 5].map((i) => <Skeleton key={i} className="h-20 rounded-none" />)}</div>
      <div className="grid xl:grid-cols-2 gap-4"><Skeleton className="h-96 rounded-none" /><Skeleton className="h-96 rounded-none" /></div>
      <Skeleton className="h-80 rounded-none" />
    </div>
  );
}

function TextList({ title, lines, empty, testId }) {
  return (
    <section className="border border-border bg-card p-4" data-testid={testId}>
      <h2 className="text-lg font-semibold uppercase tracking-wide mb-2">{title}</h2>
      {lines.length === 0 ? <p className="text-sm text-muted-foreground">{empty}</p> : (
        <ul className="list-disc pl-4 space-y-1.5 text-sm">{lines.map((l) => <li key={l}>{l}</li>)}</ul>
      )}
    </section>
  );
}

function SortPicker({ value, onChange }) {
  return (
    <div className="flex items-center gap-2 text-xs">
      <span>Sort by</span>
      <Select value={value} onValueChange={onChange}>
        <SelectTrigger className="h-8 w-[140px] rounded-none text-xs border-[#c9cbbd]" aria-label="Sort users by" data-testid="sort-select"><SelectValue /></SelectTrigger>
        <SelectContent>{SORTS.map(([v, l]) => <SelectItem key={v} value={v} className="text-xs">{l}</SelectItem>)}</SelectContent>
      </Select>
    </div>
  );
}

/** Loads the figures for the current filters; a newer request always wins. */
function useAnalytics(api, query, problem) {
  const [state, setState] = useState({ data: null, loading: true, failed: false, message: "" });
  const [attempt, setAttempt] = useState(0);
  const latest = useRef(0);
  useEffect(() => {
    const id = ++latest.current;
    if (problem) {
      setState((s) => ({ ...s, loading: false, failed: false, message: problem }));
      return;
    }
    setState((s) => ({ ...s, loading: true, failed: false, message: "" }));
    axios.get(`${api}/admin/user-activity/analytics?${query}`)
      .then((res) => { if (id === latest.current) setState({ data: res.data, loading: false, failed: false, message: "" }); })
      .catch((e) => {
        if (id !== latest.current) return;
        const refusal = e.response?.status === 400 ? e.response.data?.detail || "" : "";
        setState((s) => ({ ...s, loading: false, failed: !refusal, message: refusal }));
      });
  }, [api, query, problem, attempt]);
  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  return { ...state, retry };
}

export default function UserAnalytics({ api }) {
  const [filters, setFilters] = useState(DEFAULT_FILTERS);
  const [openWeek, setOpenWeek] = useState(null);
  const [exporting, setExporting] = useState(null);
  const query = buildQuery(filters);
  const { data, loading, failed, message, retry } = useAnalytics(api, query, periodProblem(filters));
  const set = (change) => setFilters((f) => ({ ...f, ...change }));
  const usable = !!data && !failed && !message;

  const exportFile = async (kind) => {
    setExporting(kind);
    const url = `${api}/admin/user-activity/analytics/${kind}?${query}${kind === "pdf" ? `&metric=${filters.metric}` : ""}`;
    const name = `user_activity_analytics_${data.period.start}_to_${data.period.end}.${kind}`;
    const res = await downloadPdf(axios, url, name, FILE_TYPES[kind]);
    setExporting(null);
    if (res.ok) toast.success(`${kind.toUpperCase()} downloaded`);
    else toast.error(`The ${kind.toUpperCase()} could not be created. ${res.error || "Please try again."}`);
  };

  return (
    <div className="space-y-4" data-testid="user-analytics-page">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-3xl md:text-4xl font-bold uppercase tracking-tight font-['Barlow_Condensed']">User Activity Analytics</h1>
          <p className="text-xs font-mono uppercase tracking-[0.15em] text-muted-foreground mt-1">
            {usable ? `${formatDay(data.period.start)} to ${formatDay(data.period.end)} · ${data.period.completed_weeks} completed weeks` : "Weekly use by account"}
          </p>
        </div>
        <p className="text-xs font-mono uppercase tracking-[0.15em] text-primary">Restricted</p>
      </div>

      <AnalyticsControls
        filters={filters} set={set} options={data?.options || NO_OPTIONS} unused={data?.unused_accounts}
        onReset={() => setFilters(DEFAULT_FILTERS)} onExport={exportFile} exporting={exporting} canExport={usable && !loading}
      />
      {message && <p role="status" className="text-sm border border-amber-500/40 bg-amber-500/5 text-amber-500 p-3" data-testid="period-message">{message}</p>}
      {failed && <LoadError what="user activity" onRetry={retry} />}
      {!data && loading && <LoadingView />}

      {usable && (
        <div className={`space-y-4 transition-opacity ${loading ? "opacity-50" : ""}`} aria-busy={loading}>
          <KpiCards data={data} hours={filters.hours} />
          {data.users.length === 0 ? (
            <p className="border border-border bg-card p-10 text-center text-sm text-muted-foreground" data-testid="analytics-empty">No user activity recorded for this selection.</p>
          ) : (
            <>
              <div className="grid xl:grid-cols-2 gap-4">
                <WeeklyRatingsChart data={data} onOpenWeek={setOpenWeek} />
                <WeeklyTrendChart data={data} metric={filters.metric} hours={filters.hours} onMetric={(metric) => set({ metric })} onOpenWeek={setOpenWeek} />
              </div>
              <ActivityHeatmaps data={data} hours={filters.hours} onOpenWeek={setOpenWeek} controls={<SortPicker value={filters.sort} onChange={(sort) => set({ sort })} />} />
            </>
          )}
          <div className="grid lg:grid-cols-2 gap-4">
            <TextList title="Key Usage Observations" lines={data.observations} empty="Not enough recorded activity for observations." testId="observations" />
            <TextList title="Data Quality Notes" lines={data.notes} empty="None." testId="data-notes" />
          </div>
          <p className="text-[11px] text-muted-foreground font-mono">Calculated {formatIST(data.generated_at)} from login and activity records. The amount of activity does not measure the quality of work.</p>
          <WeekDetail data={data} start={openWeek} onClose={() => setOpenWeek(null)} />
        </div>
      )}
    </div>
  );
}
