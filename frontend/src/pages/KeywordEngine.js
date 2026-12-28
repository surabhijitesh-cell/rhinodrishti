import { useState, useEffect, useCallback, useRef } from "react";
import axios from "axios";
import { Key, RefreshCw, ArrowUpDown, Search, Plus, Loader2, X } from "lucide-react";
import { Button } from "../components/ui/button";
import { Badge } from "../components/ui/badge";
import { Input } from "../components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "../components/ui/select";
import { toast } from "sonner";
import { useAuth } from "../contexts/AuthContext";

const TYPE_STYLES = {
  primary: { bg: "bg-red-900/30 text-red-300 border-red-800/40", label: "Primary Threat" },
  entity: { bg: "bg-blue-900/30 text-blue-300 border-blue-800/40", label: "Entity/Actor" },
  geo: { bg: "bg-yellow-900/30 text-yellow-300 border-yellow-800/40", label: "Geographic" },
  cross_border: { bg: "bg-purple-900/30 text-purple-300 border-purple-800/40", label: "Cross-Border" },
  emerging: { bg: "bg-green-900/30 text-green-300 border-green-800/40", label: "AI Emerging Signal" },
  expanded: { bg: "bg-slate-800/30 text-slate-300 border-slate-700/40", label: "AI Expanded" },
};

const SOURCE_LABELS = {
  seed: "Baseline",
  historical: "Historical Data",
  ai: "AI Generated",
  ai_expansion: "AI Expansion",
  adaptive: "Adaptive Learning",
  stored: "Stored",
  manual: "Manually Added",
};

export default function KeywordEngine({ api }) {
  const role = useAuth().user?.role;
  const isViewer = role === "viewer";
  const canAdd = role === "admin" || role === "analyst";
  const [keywords, setKeywords] = useState([]);
  const [typeBreakdown, setTypeBreakdown] = useState({});
  const [refreshing, setRefreshing] = useState(false);
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("all");
  const [sortBy, setSortBy] = useState("score");
  const [addType, setAddType] = useState("primary");
  const [addScore, setAddScore] = useState("60");
  const [adding, setAdding] = useState(false);
  const [newKeyword, setNewKeyword] = useState("");
  const [capacity, setCapacity] = useState(500);
  const [storedTotal, setStoredTotal] = useState(0);
  const [found, setFound] = useState(null); // search over every stored keyword
  const [searchFailed, setSearchFailed] = useState(false);
  const [notice, setNotice] = useState(null); // {ok, text}, stays until the next attempt
  const [swap, setSwap] = useState(null); // {pending, candidates, days} while the list is full

  // Adding from a long search result must not leave the outcome off screen.
  const addBox = useRef(null);
  useEffect(() => {
    if (notice || swap) addBox.current?.scrollIntoView({ block: "nearest" });
  }, [notice, swap]);

  // Words being removed: a slower refresh from an earlier click must not flash them back.
  const removing = useRef(new Set());

  const fetchKeywords = useCallback(async () => {
    try {
      const res = await axios.get(`${api}/keywords?limit=500`);
      setKeywords((res.data.keywords || []).filter(k => !removing.current.has(k.keyword)));
      setTypeBreakdown(res.data.type_breakdown || {});
      setCapacity(res.data.capacity || 500);
      setStoredTotal(res.data.stored_total || 0);
    } catch (e) { console.error(e); }
  }, [api]);

  useEffect(() => { fetchKeywords(); }, [fetchKeywords]);

  const term = search.trim();
  const runSearch = useCallback(async (signal) => {
    if (term.length < 2) return;
    try {
      const res = await axios.get(`${api}/keywords/search`, { params: { q: term }, signal });
      setFound(res.data);
      setSearchFailed(false);
    } catch (e) {
      if (axios.isCancel(e)) return;
      setFound(null);
      setSearchFailed(true);
    }
  }, [api, term]);

  useEffect(() => {
    setFound(null);
    setSearchFailed(false);
    const controller = new AbortController();
    const timer = setTimeout(() => runSearch(controller.signal), 300);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [runSearch]);

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      const res = await axios.post(`${api}/keywords/refresh`);
      const added = res.data?.added ?? 0;
      toast.success(`Added ${added} new keyword${added === 1 ? "" : "s"}`);
      await fetchKeywords();
    } catch (e) {
      toast.error(e.response?.data?.detail || "AI keyword refresh failed");
    } finally {
      setRefreshing(false);
    }
  };

  const addKeyword = async (entry, replace) => {
    setAdding(true);
    setNotice(null);
    try {
      const res = await axios.post(`${api}/keywords/add`, { ...entry, replace });
      setNotice({ ok: true, text: res.data.message });
      setSwap(null);
      setNewKeyword("");
      await Promise.all([fetchKeywords(), runSearch()]);
    } catch (e) {
      const detail = e.response?.data?.detail;
      if (detail?.reason === "full") {
        await offerReplacements(entry);
      } else {
        setSwap(null);
        setNotice({ ok: false, text: detail?.message || (typeof detail === "string" ? detail : "Could not add the keyword. Please try again.") });
      }
    }
    setAdding(false);
  };

  const offerReplacements = async (entry) => {
    setSwap({ pending: entry, candidates: null });
    try {
      const res = await axios.get(`${api}/keywords/replacements`);
      setSwap({ pending: entry, candidates: res.data.candidates, days: res.data.days });
    } catch (e) {
      setSwap(null);
      setNotice({ ok: false, text: "The list is full, and the replacement choices could not be loaded. Please try again." });
    }
  };

  const removeKeyword = async (keyword) => {
    removing.current.add(keyword);
    setKeywords(list => list.filter(k => k.keyword !== keyword));
    try {
      const res = await axios.post(`${api}/keywords/remove`, { keyword });
      toast.success(res.data.message);
    } catch (e) {
      toast.error(e.response?.data?.detail || `Could not remove "${keyword}". Please try again.`);
      removing.current.delete(keyword);
    }
    await Promise.all([fetchKeywords(), runSearch()]);
    removing.current.delete(keyword);
  };

  const handleAddKeyword = () => {
    const keyword = newKeyword.trim();
    if (keyword.length >= 2) addKeyword({ keyword, type: addType, score: parseInt(addScore, 10) });
  };

  const searching = term.length >= 2;
  const filtered = (searching ? found?.keywords || [] : keywords.filter(k => k.keyword.toLowerCase().includes(term.toLowerCase())))
    .filter(k => typeFilter === "all" || k.type === typeFilter)
    .slice().sort((a, b) => {
      if (sortBy === "score") return b.score - a.score;
      if (sortBy === "alpha") return a.keyword.localeCompare(b.keyword);
      if (sortBy === "type") return a.type.localeCompare(b.type);
      return 0;
    });

  const mine = filtered.filter(k => k.mine);
  const others = filtered.filter(k => !k.mine);
  const canPromote = canAdd && searching;

  const renderChip = (kw) => {
    const scoreColor = kw.score >= 70 ? "text-red-400" : kw.score >= 40 ? "text-yellow-400" : "text-green-400";
    const inactive = kw.status && kw.status !== "active";
    return (
      <span
        key={kw.keyword}
        className={`text-[11px] px-2 py-0.5 border font-mono inline-flex items-center gap-1.5 cursor-default hover:brightness-125 transition-all ${
          (TYPE_STYLES[kw.type] || {}).bg || "bg-muted"
        } ${inactive ? "border-dashed" : ""}`}
        title={`Type: ${(TYPE_STYLES[kw.type] || {}).label || kw.type}\nScore: ${kw.score}/100\nSource: ${SOURCE_LABELS[kw.source] || kw.source || "generated"}`}
        data-testid="keyword-chip"
      >
        {kw.keyword}
        <span className={`text-[9px] font-bold ${scoreColor}`}>{kw.score}</span>
        {inactive && <span className="text-[9px] text-muted-foreground">{kw.status === "retired" ? "removed" : "not in use"}</span>}
        {canPromote && (!kw.mine || inactive) && (
          <button
            type="button"
            onClick={() => addKeyword({ keyword: kw.keyword, type: kw.type, score: Math.min(100, Math.max(1, kw.score)) })}
            disabled={adding}
            aria-label={`Add ${kw.keyword} to my list`}
            className="text-[9px] font-bold text-primary hover:underline disabled:opacity-50"
          >
            + Add to my list
          </button>
        )}
        {canAdd && !inactive && (
          <button
            type="button"
            onClick={() => removeKeyword(kw.keyword)}
            aria-label={`Remove ${kw.keyword}`}
            title={`Remove ${kw.keyword}`}
            className="-mr-1 p-1 text-muted-foreground hover:text-red-400 focus-visible:text-red-400"
          >
            <X size={11} />
          </button>
        )}
      </span>
    );
  };

  const scoreDistribution = {
    high: keywords.filter(k => k.score >= 70).length,
    medium: keywords.filter(k => k.score >= 40 && k.score < 70).length,
    low: keywords.filter(k => k.score < 40).length,
  };

  return (
    <div className="space-y-5 p-4 md:p-6" data-testid="keyword-engine-page">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div>
          <h1 className="font-mono text-2xl font-bold tracking-tight flex items-center gap-2">
            <Key size={24} className="text-primary" /> Dynamic Keyword Engine
          </h1>
          <p className="text-xs text-muted-foreground font-mono mt-1">
            AI-powered intelligence keyword generation driving RSS detection
          </p>
        </div>
        {!isViewer && (
        <Button
          data-testid="ai-refresh-btn"
          onClick={handleRefresh}
          disabled={refreshing}
          variant="outline"
          className="font-mono text-xs rounded-none"
        >
          <RefreshCw size={14} className={refreshing ? "animate-spin mr-1" : "mr-1"} />
          {refreshing ? "AI Generating..." : "AI Refresh Keywords"}
        </Button>
        )}
      </div>

      {/* Stats bar */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3" data-testid="keyword-stats">
        <div className="bg-card/60 border border-border/50 p-3">
          <div className="text-[10px] text-muted-foreground uppercase tracking-wider font-mono">Keywords in use</div>
          <div className="text-2xl font-mono font-bold mt-1">{keywords.length}<span className="text-sm text-muted-foreground"> of {capacity}</span></div>
          <div className="text-[10px] text-muted-foreground font-mono">{storedTotal.toLocaleString("en-IN")} stored in all</div>
        </div>
        <div className="bg-card/60 border border-border/50 p-3">
          <div className="text-[10px] text-muted-foreground uppercase tracking-wider font-mono">High Score (70+)</div>
          <div className="text-2xl font-mono font-bold mt-1 text-red-400">{scoreDistribution.high}</div>
        </div>
        <div className="bg-card/60 border border-border/50 p-3">
          <div className="text-[10px] text-muted-foreground uppercase tracking-wider font-mono">Medium (40-69)</div>
          <div className="text-2xl font-mono font-bold mt-1 text-yellow-400">{scoreDistribution.medium}</div>
        </div>
        <div className="bg-card/60 border border-border/50 p-3">
          <div className="text-[10px] text-muted-foreground uppercase tracking-wider font-mono">Low (&lt;40)</div>
          <div className="text-2xl font-mono font-bold mt-1 text-green-400">{scoreDistribution.low}</div>
        </div>
      </div>

      {/* Type breakdown */}
      <div className="flex flex-wrap gap-2" data-testid="type-breakdown">
        {Object.entries(typeBreakdown).map(([type, count]) => (
          <button
            key={type}
            onClick={() => setTypeFilter(typeFilter === type ? "all" : type)}
            className={`text-[10px] px-2.5 py-1 border font-mono transition-all ${
              typeFilter === type ? "ring-1 ring-primary" : ""
            } ${(TYPE_STYLES[type] || {}).bg || "bg-muted"}`}
            data-testid={`type-filter-${type}`}
          >
            {(TYPE_STYLES[type] || {}).label || type}: {count}
          </button>
        ))}
        {typeFilter !== "all" && (
          <button onClick={() => setTypeFilter("all")} className="text-[10px] text-primary font-mono hover:underline">
            Clear filter
          </button>
        )}
      </div>

      {/* Add a keyword */}
      {canAdd && (
        <div className="border border-dashed border-primary/30 bg-primary/5 p-4" ref={addBox} data-testid="add-keyword-prompt">
          <p className="text-xs text-muted-foreground font-mono mb-3">Add a keyword. Use a short phrase as it appears in the news, such as "Bangladesh Air Force".</p>
          <div className="flex flex-wrap items-end gap-3">
            <div>
              <p className="text-[9px] uppercase tracking-wider text-muted-foreground font-mono mb-1">Keyword</p>
              <Input
                value={newKeyword}
                onChange={e => setNewKeyword(e.target.value)}
                placeholder="New keyword..."
                className="w-[200px] h-8 rounded-none text-xs font-mono"
                data-testid="add-keyword-input"
              />
            </div>
            <div>
              <p className="text-[9px] uppercase tracking-wider text-muted-foreground font-mono mb-1">Type</p>
              <Select value={addType} onValueChange={setAddType}>
                <SelectTrigger className="w-[160px] h-8 rounded-none text-xs font-mono" data-testid="add-keyword-type">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent className="rounded-none">
                  <SelectItem value="primary" className="text-xs">Primary Threat</SelectItem>
                  <SelectItem value="entity" className="text-xs">Entity/Actor</SelectItem>
                  <SelectItem value="geo" className="text-xs">Geographic</SelectItem>
                  <SelectItem value="cross_border" className="text-xs">Cross-Border</SelectItem>
                  <SelectItem value="emerging" className="text-xs">Emerging Signal</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div>
              <p className="text-[9px] uppercase tracking-wider text-muted-foreground font-mono mb-1">Score</p>
              <Select value={addScore} onValueChange={setAddScore}>
                <SelectTrigger className="w-[110px] h-8 rounded-none text-xs font-mono" data-testid="add-keyword-score">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent className="rounded-none">
                  <SelectItem value="90" className="text-xs">90 (Critical)</SelectItem>
                  <SelectItem value="75" className="text-xs">75 (High)</SelectItem>
                  <SelectItem value="60" className="text-xs">60 (Medium)</SelectItem>
                  <SelectItem value="40" className="text-xs">40 (Low)</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <Button
              onClick={handleAddKeyword}
              disabled={adding || newKeyword.trim().length < 2}
              className="h-8 rounded-none text-xs font-mono uppercase tracking-wider"
              data-testid="add-keyword-btn"
            >
              {adding ? <Loader2 size={12} className="mr-1 animate-spin" /> : <Plus size={12} className="mr-1" />}
              Add Keyword
            </Button>
          </div>
          {notice && (
            <p role="status" className={`mt-3 text-xs font-mono ${notice.ok ? "text-green-400" : "text-red-400"}`} data-testid="keyword-notice">
              {notice.text}
            </p>
          )}
          {swap && (
            <div role="status" className="mt-3 border border-amber-500/40 bg-amber-500/5 p-3" data-testid="keyword-swap">
              <p className="text-xs font-mono mb-2">
                The list is full ({capacity} keywords). Choose one to swap out for "{swap.pending.keyword}".
              </p>
              {!swap.candidates && <p className="text-xs font-mono text-muted-foreground flex items-center"><Loader2 size={12} className="mr-1 animate-spin" /> Finding the least used keywords...</p>}
              {swap.candidates && (
                <>
                  <ul className="space-y-1.5">
                    {swap.candidates.map(c => (
                      <li key={c.keyword} className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs font-mono">
                        <Button
                          variant="outline"
                          disabled={adding}
                          onClick={() => addKeyword(swap.pending, c.keyword)}
                          className="h-7 rounded-none text-[11px]"
                          aria-label={`Swap out ${c.keyword}`}
                        >
                          Swap out
                        </Button>
                        <span className="font-bold">{c.keyword}</span>
                        <span className="text-muted-foreground">
                          {c.uses === 0 ? "no stories" : `${c.uses} ${c.uses === 1 ? "story" : "stories"}`} in {swap.days} days, score {c.score}
                        </span>
                      </li>
                    ))}
                  </ul>
                  <p className="text-[11px] text-muted-foreground font-mono mt-2">
                    A swapped-out keyword is kept. Search for it to bring it back.
                  </p>
                </>
              )}
              <button type="button" onClick={() => setSwap(null)} className="text-[11px] font-mono underline text-muted-foreground mt-2">Cancel</button>
            </div>
          )}
        </div>
      )}

      {/* Search + Sort */}
      <div className="flex flex-col md:flex-row gap-3">
        <div className="relative flex-1 max-w-md">
          <Search size={14} className="absolute left-2 top-1/2 -translate-y-1/2 text-muted-foreground" />
          <Input
            data-testid="keyword-search"
            placeholder="Search all stored keywords..."
            aria-label="Search all stored keywords"
            value={search}
            onChange={e => setSearch(e.target.value)}
            className="pl-8 h-8 text-xs font-mono rounded-none"
          />
        </div>
        <div className="flex gap-1">
          {[
            { key: "score", label: "Score" },
            { key: "alpha", label: "A-Z" },
            { key: "type", label: "Type" },
          ].map(s => (
            <button
              key={s.key}
              onClick={() => setSortBy(s.key)}
              className={`text-[10px] px-2 py-1 font-mono border ${
                sortBy === s.key ? "bg-primary text-primary-foreground" : "bg-muted/30 text-muted-foreground"
              }`}
            >
              <ArrowUpDown size={9} className="inline mr-0.5" /> {s.label}
            </button>
          ))}
        </div>
      </div>

      {/* Keyword grid */}
      <div className="bg-card/60 border border-border/50 p-4" data-testid="keyword-grid">
        <div className="text-[10px] text-muted-foreground font-mono mb-3 uppercase tracking-wider" data-testid="keyword-count" aria-live="polite">
          {!searching && `Showing ${filtered.length} of ${keywords.length} keywords in use`}
          {searching && found && `${found.total} match${found.total === 1 ? "" : "es"} in all stored keywords${found.total > found.keywords.length ? `, showing the top ${found.keywords.length}` : ""}`}
          {searching && !found && !searchFailed && "Searching all stored keywords..."}
          {typeFilter !== "all" && ` (filtered: ${(TYPE_STYLES[typeFilter] || {}).label || typeFilter})`}
        </div>
        {searchFailed && (
          <p className="text-xs text-red-400 font-mono mb-3">
            Search failed. <button type="button" onClick={() => runSearch()} className="underline">Try again</button>
          </p>
        )}
        {mine.length > 0 && (
          <div className="mb-4" data-testid="my-keywords">
            <h2 className="text-xs font-mono font-bold text-primary mb-2">Added by you and your team ({mine.length})</h2>
            <div className="flex flex-wrap gap-1.5">{mine.map(renderChip)}</div>
          </div>
        )}
        {mine.length > 0 && others.length > 0 && (
          <h2 className="text-xs font-mono font-bold text-muted-foreground mb-2">Built in and learned by the app ({others.length})</h2>
        )}
        <div className="flex flex-wrap gap-1.5">{others.map(renderChip)}</div>
        {filtered.length === 0 && !searchFailed && (!searching || found) && (
          <p className="text-xs text-muted-foreground font-mono text-center py-6">No keywords match your filters.</p>
        )}
      </div>

      {/* Legend */}
      <div className="bg-card/40 border border-border/30 p-3">
        <div className="text-[10px] text-muted-foreground font-mono uppercase tracking-wider mb-2">Legend</div>
        <div className="flex flex-wrap gap-3">
          {Object.entries(TYPE_STYLES).map(([type, style]) => (
            <div key={type} className="flex items-center gap-1.5">
              <span className={`w-3 h-3 border ${style.bg}`} />
              <span className="text-[10px] text-muted-foreground font-mono">{style.label}</span>
            </div>
          ))}
        </div>
        <div className="flex flex-wrap gap-3 mt-2">
          <span className="text-[10px] font-mono"><span className="text-red-400 font-bold">70+</span> = High priority</span>
          <span className="text-[10px] font-mono"><span className="text-yellow-400 font-bold">40-69</span> = Medium</span>
          <span className="text-[10px] font-mono"><span className="text-green-400 font-bold">&lt;40</span> = Low</span>
        </div>
      </div>
    </div>
  );
}
