import { ChevronDown, Download, FileSpreadsheet, Loader2, RotateCcw } from "lucide-react";
import { Button } from "../ui/button";
import { Checkbox } from "../ui/checkbox";
import { Input } from "../ui/input";
import { Popover, PopoverContent, PopoverTrigger } from "../ui/popover";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "../ui/select";
import { METRICS } from "../../lib/activityAnalytics";

const PERIODS = [
  ...[4, 8, 12, 26].map((n) => ({ value: String(n), label: `Last ${n} completed weeks` })),
  { value: "custom", label: "Custom range" },
];
const ALL = "all";
const todayIst = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date());

function Field({ label, children }) {
  return (
    <div>
      <span className="text-[10px] uppercase tracking-wider text-muted-foreground font-mono block mb-1">{label}</span>
      {children}
    </div>
  );
}

function Picker({ label, value, onChange, options, width, testId }) {
  return (
    <Field label={label}>
      <Select value={value} onValueChange={onChange}>
        <SelectTrigger className={`${width} h-9 rounded-none text-xs`} aria-label={label} data-testid={testId}><SelectValue /></SelectTrigger>
        <SelectContent>{options.map((o) => <SelectItem key={o.value} value={o.value} className="text-xs">{o.label}</SelectItem>)}</SelectContent>
      </Select>
    </Field>
  );
}

function UserPicker({ users, selected, onChange }) {
  const toggle = (name) => onChange(selected.includes(name) ? selected.filter((n) => n !== name) : [...selected, name]);
  const text = selected.length === 0 ? "All users" : selected.length === 1 ? selected[0] : `${selected.length} users`;
  return (
    <Field label="Users">
      <Popover>
        <PopoverTrigger asChild>
          <Button variant="outline" className="h-9 w-[150px] justify-between rounded-none text-xs font-normal" aria-label={`Users: ${text}`} data-testid="user-filter">
            <span className="truncate">{text}</span><ChevronDown size={14} className="opacity-50" />
          </Button>
        </PopoverTrigger>
        <PopoverContent align="start" className="w-60 max-h-80 overflow-y-auto rounded-none p-2">
          <button type="button" className="w-full text-left text-xs px-2 py-1.5 hover:bg-muted" onClick={() => onChange([])}>All users</button>
          {users.map((u) => (
            <label key={u.username} className="flex items-center gap-2 px-2 py-1.5 text-xs cursor-pointer hover:bg-muted">
              <Checkbox checked={selected.includes(u.username)} onCheckedChange={() => toggle(u.username)} />
              <span className="font-medium">{u.username}</span><span className="ml-auto text-muted-foreground">{u.iod}</span>
            </label>
          ))}
        </PopoverContent>
      </Popover>
    </Field>
  );
}

function Tick({ checked, onChange, children }) {
  return (
    <label className="inline-flex items-center gap-2 text-xs cursor-pointer">
      <Checkbox checked={checked} onCheckedChange={(v) => onChange(v === true)} /> <span>{children}</span>
    </label>
  );
}

function DateField({ label, value, onChange, testId }) {
  return (
    <Field label={label}>
      <Input
        type="date" value={value} max={todayIst()} onChange={(e) => onChange(e.target.value)} aria-label={label} data-testid={testId}
        className="h-9 rounded-none text-xs w-[150px] [&::-webkit-calendar-picker-indicator]:invert [&::-webkit-calendar-picker-indicator]:opacity-50"
      />
    </Field>
  );
}

function ExportButton({ busy, disabled, icon: Icon, primary, onClick, testId, children }) {
  return (
    <Button variant={primary ? "default" : "outline"} size="sm" className="h-9 rounded-none text-xs uppercase tracking-wider" disabled={disabled} onClick={onClick} data-testid={testId}>
      {busy ? <Loader2 size={14} className="mr-1.5 animate-spin" /> : <Icon size={14} className="mr-1.5" />}
      {busy ? "Preparing…" : children}
    </Button>
  );
}

export default function AnalyticsControls({ filters, set, options, unused, onReset, onExport, exporting, canExport }) {
  const iods = [{ value: ALL, label: "All IODs" }, ...options.iods.map((i) => ({ value: i, label: i }))];
  const users = options.users.filter((u) => !filters.iod || u.iod === filters.iod);
  const blocked = !!exporting || !canExport;
  return (
    <div className="border border-border bg-card p-4 space-y-3" data-testid="analytics-controls">
      <div className="flex flex-wrap items-end gap-3">
        <Picker label="Reporting period" width="w-[190px]" value={filters.period} onChange={(period) => set({ period })} options={PERIODS} testId="period-select" />
        {filters.period === "custom" && (
          <>
            <DateField label="From" value={filters.from} onChange={(from) => set({ from })} testId="custom-from" />
            <DateField label="To" value={filters.to} onChange={(to) => set({ to })} testId="custom-to" />
            <div className="pb-2"><Tick checked={filters.includePartial} onChange={(includePartial) => set({ includePartial })}>Include partial weeks</Tick></div>
          </>
        )}
        <Picker label="IOD" width="w-[120px]" value={filters.iod || ALL} onChange={(v) => set({ iod: v === ALL ? "" : v, users: [] })} options={iods} testId="iod-select" />
        <UserPicker users={users} selected={filters.users} onChange={(chosen) => set({ users: chosen })} />
        <Picker label="Trend figure" width="w-[160px]" value={filters.metric} onChange={(metric) => set({ metric })} options={METRICS} testId="metric-select" />
        <Button variant="ghost" size="sm" className="h-9 rounded-none text-xs" onClick={onReset} data-testid="reset-filters"><RotateCcw size={13} className="mr-1.5" /> Reset filters</Button>
        <div className="flex gap-2 ml-auto">
          <ExportButton icon={FileSpreadsheet} busy={exporting === "csv"} disabled={blocked} onClick={() => onExport("csv")} testId="export-csv">Export CSV</ExportButton>
          <ExportButton icon={Download} primary busy={exporting === "pdf"} disabled={blocked} onClick={() => onExport("pdf")} testId="export-pdf">Download PDF</ExportButton>
        </div>
      </div>
      <div className="flex flex-wrap gap-x-6 gap-y-2">
        <Tick checked={filters.compare} onChange={(compare) => set({ compare })}>Compare with the preceding period</Tick>
        <Tick checked={filters.hours === "corrected"} onChange={(v) => set({ hours: v ? "corrected" : "reported" })}>Use corrected active hours</Tick>
        <Tick checked={filters.includeUnused} onChange={(includeUnused) => set({ includeUnused })}>
          Show accounts with no recorded activity{unused ? ` (${unused})` : ""}
        </Tick>
      </div>
    </div>
  );
}
