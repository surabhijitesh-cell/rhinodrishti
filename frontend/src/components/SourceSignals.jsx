import { useState, useEffect } from "react";
import axios from "axios";
import { ShieldCheck, VolumeX } from "lucide-react";
import Tip from "./Tip";
import LoadError from "./LoadError";

const BANDS = {
  high:   { label: "High",   cls: "bg-green-950/40 border-green-800/40 text-green-300" },
  medium: { label: "Medium", cls: "bg-amber-950/40 border-amber-800/40 text-amber-300" },
  low:    { label: "Low",    cls: "bg-red-950/40 border-red-800/40 text-red-300" },
};

const SCORE_HELP =
  "Source credibility, 0-100, recalculated nightly from the last 90 days: 60% how relevant analysts " +
  "rate this source's stories, 40% how often another source reports the same story. It measures " +
  "track record, not whether this particular story is true.";

// Scores are the same for every signed-in user, so one fetch serves every card on the page.
let _scores = null;
let _promise = null;

function loadScores(api) {
  if (_scores) return Promise.resolve(_scores);
  if (!_promise) {
    _promise = axios.get(`${api}/sources/credibility`)
      .then(r => { _scores = r.data?.scores || {}; return _scores; })
      .catch(() => { _promise = null; return {}; }); // a later card retries
  }
  return _promise;
}

export function CredibilityBadge({ api, source }) {
  const [entry, setEntry] = useState(() => _scores?.[source] || null);

  useEffect(() => {
    let alive = true;
    if (api && source) loadScores(api).then(s => { if (alive) setEntry(s[source] || null); });
    return () => { alive = false; };
  }, [api, source]);

  if (!entry) return null; // not enough data for this source yet
  const [score, band] = entry;
  const style = BANDS[band] || BANDS.medium;
  return (
    <Tip text={SCORE_HELP} side="bottom">
      <span className={`inline-flex shrink-0 items-center gap-0.5 px-1 rounded-sm border text-[10px] whitespace-nowrap ${style.cls}`}
            data-testid="card-credibility">
        <ShieldCheck size={9} />{score}
      </span>
    </Tip>
  );
}

export function GoneQuietList({ api }) {
  const [rows, setRows] = useState(null);

  useEffect(() => {
    axios.get(`${api}/admin/quiet-sources`)
      .then(r => setRows(r.data?.sources || []))
      .catch(() => setRows(null));
  }, [api]);

  if (!rows?.length) return null;
  return (
    <div className="rounded border border-amber-800/40 bg-amber-950/20 p-2 space-y-1" data-testid="gone-quiet-list">
      <p className="flex items-center gap-1.5 text-xs font-semibold text-amber-300">
        <VolumeX size={12} /> Gone quiet ({rows.length})
        <span className="font-normal text-muted-foreground">
          busy sources far below their usual day, while our collection from them works
        </span>
      </p>
      <ul className="text-xs space-y-0.5">
        {rows.map(q => (
          <li key={q.source} className="flex gap-2">
            <span className="font-medium">{q.source}</span>
            <span className="font-mono text-muted-foreground">
              {q.last_24h} in the last 24 h · usually {q.usual_per_day} a day
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

const pct = v => (v == null ? "—" : `${Math.round(v * 100)}%`);

const SORTS = {
  score: (a, b) => b.score - a.score,
  ratings: (a, b) => b.n_ratings - a.n_ratings,
  name: (a, b) => a.source.localeCompare(b.source),
};

export function SourceCredibilityPanel({ api }) {
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState("score");

  const load = () => {
    setFailed(false);
    axios.get(`${api}/admin/source-credibility`)
      .then(r => setData(r.data))
      .catch(() => setFailed(true));
  };

  useEffect(() => { load(); }, [api]); // eslint-disable-line react-hooks/exhaustive-deps

  const q = query.trim().toLowerCase();
  const rows = (data?.sources || [])
    .filter(s => !q || s.source.toLowerCase().includes(q))
    .sort(SORTS[sort]);

  return (
    <div className="rounded-lg border border-border bg-card p-4 space-y-3" data-testid="source-credibility-panel">
      <div className="flex flex-wrap items-center gap-2">
        <ShieldCheck size={14} className="text-emerald-400" />
        <h2 className="text-sm font-semibold uppercase tracking-widest font-['Barlow_Condensed']">
          Source credibility
        </h2>
        <Tip text={SCORE_HELP} side="bottom">
          <span className="text-[10px] text-muted-foreground underline decoration-dotted cursor-help">how it works</span>
        </Tip>
        {data && (
          <span className="text-[10px] font-mono text-muted-foreground ml-auto">
            {data.sources.length} scored · {data.insufficient} with not enough data yet
          </span>
        )}
      </div>

      {failed && <LoadError what="source credibility" onRetry={load} />}

      {!failed && data && data.sources.length === 0 && (
        <p className="text-xs text-muted-foreground">
          No scores yet. They are calculated nightly, and once shortly after the server starts.
        </p>
      )}

      {!failed && data?.sources.length > 0 && (
        <>
          <div className="flex flex-wrap gap-2 items-center">
            <input
              value={query} onChange={e => setQuery(e.target.value)} placeholder="Search sources"
              aria-label="Search sources"
              className="h-7 px-2 text-xs rounded border border-border bg-background w-56"
            />
            <label className="text-[10px] text-muted-foreground flex items-center gap-1">
              Sort
              <select value={sort} onChange={e => setSort(e.target.value)}
                      className="h-7 px-1 text-xs rounded border border-border bg-background">
                <option value="score">Score</option>
                <option value="ratings">Most rated</option>
                <option value="name">Name</option>
              </select>
            </label>
          </div>
          <div className="overflow-x-auto max-h-96 overflow-y-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-[10px] uppercase text-muted-foreground">
                  <th className="py-1 pr-2">Score</th>
                  <th className="py-1 pr-2">Source</th>
                  <th className="py-1 pr-2 text-right">Analyst rating (1-6)</th>
                  <th className="py-1 pr-2 text-right">Confirmed by others</th>
                  <th className="py-1 text-right">Relevance</th>
                </tr>
              </thead>
              <tbody>
                {rows.map(s => {
                  const style = BANDS[s.band] || BANDS.medium;
                  return (
                    <tr key={s.source} className="border-t border-border/50">
                      <td className="py-1 pr-2">
                        <span className={`inline-block px-1.5 py-0.5 rounded border text-[10px] font-mono ${style.cls}`}>
                          {s.score} {style.label}
                        </span>
                      </td>
                      <td className="py-1 pr-2 font-medium">{s.source}</td>
                      <td className="py-1 pr-2 text-right font-mono">
                        {s.avg_rating ?? "—"} <span className="text-muted-foreground">({s.n_ratings})</span>
                      </td>
                      <td className="py-1 pr-2 text-right font-mono">
                        {pct(s.corroboration_rate)} <span className="text-muted-foreground">({s.corroborated}/{s.kept})</span>
                      </td>
                      <td className="py-1 text-right font-mono text-muted-foreground"
                          title="Share of this source's stories the AI kept for the North East. Shown only: it does not lower the score.">
                        {pct(s.relevance_rate)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
