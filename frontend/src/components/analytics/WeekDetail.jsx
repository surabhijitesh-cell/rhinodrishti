import { AlertTriangle } from "lucide-react";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "../ui/dialog";
import { FLAG_TEXT, formatValue, metricValue, weekDates, weekStatus } from "../../lib/activityAnalytics";

const COLUMNS = [
  ["Logins", (c) => formatValue(c.logins, "logins")],
  ["Reported hours", (c) => formatValue(metricValue(c, "hours", "reported"), "hours")],
  ["Corrected hours", (c) => formatValue(metricValue(c, "hours", "corrected"), "hours")],
  ["Ratings", (c) => formatValue(c.ratings, "ratings")],
  ["Uploads", (c) => formatValue(c.uploads, "uploads")],
  ["Training", (c) => formatValue(c.training, "training")],
];

const figures = (cell) => COLUMNS.map(([name, show]) => <td key={name} className="pr-3 text-right tabular-nums">{show(cell)}</td>);

function UserRow({ user, cell }) {
  return (
    <tr className="border-b border-border/50">
      <td className="py-1.5 pr-3 font-semibold whitespace-nowrap">
        {user.username}
        {cell?.flags.includes("over_limit") && (
          <span title={FLAG_TEXT.over_limit}><AlertTriangle size={12} className="inline ml-1.5 text-amber-500" aria-label={FLAG_TEXT.over_limit} /></span>
        )}
      </td>
      <td className="pr-3">{user.iod}</td>
      {cell ? figures(cell) : <td colSpan={COLUMNS.length} className="pr-3 text-right italic text-muted-foreground">No data</td>}
    </tr>
  );
}

/** One week's figures for every user in the current view. */
export default function WeekDetail({ data, start, onClose }) {
  const index = data.weeks.findIndex((w) => w.start === start);
  const week = data.weeks[index];
  return (
    <Dialog open={!!week} onOpenChange={(open) => !open && onClose()}>
      {week && (
        <DialogContent className="max-w-3xl max-h-[85vh] overflow-y-auto rounded-none" data-testid="week-detail">
          <DialogHeader>
            <DialogTitle className="uppercase tracking-wide">{weekDates(week)}</DialogTitle>
            <DialogDescription>{week.complete ? "Complete week" : "Partial week"}. Days follow India Standard Time.</DialogDescription>
          </DialogHeader>
          {week.recording === "none" ? <p className="text-sm">{`Nothing was recorded here (${weekStatus(week)}).`}</p> : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-border text-left text-muted-foreground">
                    <th className="py-1.5 pr-3">User</th><th className="pr-3">IOD</th>
                    {COLUMNS.map(([name]) => <th key={name} className="pr-3 text-right">{name}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {data.users.map((u) => <UserRow key={u.username} user={u} cell={u.weeks[index]} />)}
                  <tr className="font-bold"><td className="py-1.5 pr-3" colSpan={2}>Total</td>{figures(week.totals)}</tr>
                </tbody>
              </table>
            </div>
          )}
        </DialogContent>
      )}
    </Dialog>
  );
}
