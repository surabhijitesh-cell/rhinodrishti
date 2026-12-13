// Shared pieces of the User Activity Analytics screen. All figures come from
// the server payload; nothing here counts anything a second time.

export const METRICS = [
  { value: "logins", label: "Logins" },
  { value: "ratings", label: "Ratings" },
  { value: "hours", label: "Active hours" },
  { value: "uploads", label: "Uploads" },
  { value: "training", label: "Training activities" },
];

export const metricLabel = (metric) => METRICS.find((m) => m.value === metric)?.label || metric;

/** A cell's value for a metric (hours for active time); null when there is no data. */
export function metricValue(cell, metric, hours) {
  if (!cell) return null;
  return metric === "hours" ? cell[`${hours}_minutes`] / 60 : cell[metric];
}

export function formatValue(value, metric) {
  if (value === null || value === undefined) return "–";
  const digits = metric === "hours" ? 1 : 0;
  return value.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

export function formatDay(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

export const weekDates = (week) => `${formatDay(week.start)} to ${formatDay(week.end)}`;

/** Short status under a week's name; empty for an ordinary complete week. */
export function weekStatus(week) {
  if (week.recording === "none") return "no data";
  if (!week.complete) return "partial week";
  return week.recording === "partial" ? "part recorded" : "";
}

export const FLAG_TEXT = {
  over_limit: "Impossible figure: more active time than the period has hours",
  overlap: "Includes overlapping logins or time outside this week",
};

export const DEFAULT_FILTERS = {
  period: "8", from: "", to: "", includePartial: false,
  iod: "", users: [], metric: "logins", sort: "ratings", hours: "reported",
  includeUnused: false, compare: true,
};

/** Query string shared by the screen and both exports, so they always agree. */
export function buildQuery(f) {
  const q = new URLSearchParams();
  if (f.period === "custom") {
    q.set("date_from", f.from);
    q.set("date_to", f.to);
    q.set("include_partial", f.includePartial);
  } else {
    q.set("weeks", f.period);
  }
  if (f.iod) q.set("iod", f.iod);
  f.users.forEach((u) => q.append("users", u));
  q.set("sort", f.sort);
  q.set("hours", f.hours);
  q.set("include_unused", f.includeUnused);
  q.set("compare", f.compare);
  return q.toString();
}

/** A plain message when the chosen dates cannot be used yet, otherwise "". */
export function periodProblem(f) {
  if (f.period !== "custom") return "";
  if (!f.from || !f.to) return "Choose a start and an end date.";
  return f.from > f.to ? "The start date must not be after the end date." : "";
}

// Chart surfaces stay off-white in both themes, as in the PDF.
export const INK = "#28302a";
export const MUTED_INK = "#5f675c";
export const PAPER = "#faf9f4";
