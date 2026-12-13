import { useState, useEffect } from "react";
import { Link, useLocation } from "react-router-dom";
import { useTheme } from "./ThemeProvider";
import { useAuth } from "../contexts/AuthContext";
import { formatIST } from "../lib/time";
import { useAdminIod } from "../contexts/AdminIodContext";
import {
  Shield, LayoutDashboard, Newspaper, FileText, TrendingUp,
  Globe, Bell, ChevronLeft, ChevronRight, Sun, Moon, Search,
  Activity, Menu, X, Upload, GitBranch, Settings, Network, Key, BookOpen, Brain,
  LogOut, Users, Megaphone, HelpCircle, RotateCcw, Target, Bot, CalendarDays, BarChart3
} from "lucide-react";
import { Input } from "../components/ui/input";
import { Button } from "../components/ui/button";
import { Badge } from "../components/ui/badge";
import Tip from "./Tip";
import { useTour } from "../contexts/TourContext";
import PageErrorBoundary from "./PageErrorBoundary";
import NotificationBell from "./NotificationBell";

const ALL_NAV_ITEMS = [
  {
    path: "/", label: "Dashboard", icon: LayoutDashboard, roles: ["admin", "analyst", "viewer"],
    tooltip: "Command centre — live intelligence stats, source scanner panel, NER map and latest items.",
  },
  {
    path: "/feed", label: "Intelligence Feed", icon: Newspaper, roles: ["admin", "analyst", "viewer"],
    tooltip: "Full searchable, filterable list of all AI-classified intelligence items. Rate, sort and export.",
  },
  {
    path: "/cross-border", label: "Cross-Border", icon: Globe, roles: ["admin", "analyst", "viewer"],
    tooltip: "Bangladesh & Myanmar intelligence grouped by Diplomatic, Defence, Internal Politics and Economics.",
  },
  {
    path: "/daily-brief", label: "Periodic Briefs", icon: CalendarDays, roles: ["admin", "analyst", "viewer"],
    tooltip: "AI-generated daily, fortnightly and monthly intelligence briefs. Exportable as PDF.",
  },
  {
    path: "/report-agent", label: "Custom Brief Generator", icon: Bot, roles: ["admin"],
    tooltip: "Admin only — chat-driven, configurable intelligence brief generation (monthly & fortnightly) grounded in PAOIs, faultlines and the live corpus.",
  },
  {
    path: "/trends", label: "Trends", icon: TrendingUp, roles: ["admin", "analyst", "viewer"],
    tooltip: "Multi-timeframe severity evolution, state-wise stability index, cross-border correlation and drill-down intelligence center.",
  },
  {
    path: "/faultlines", label: "Faultlines", icon: Target, roles: ["admin", "analyst", "viewer"],
    tooltip: "Continuous monitoring of regional faultlines — daily scoring, cross-impact, warning banners, and monthly state-wise reports.",
  },
  {
    path: "/patterns", label: "Patterns", icon: GitBranch, roles: ["admin", "analyst", "viewer"],
    tooltip: "Automatically detected recurring threat clusters with escalation risk levels (CRITICAL → LOW).",
  },
  {
    path: "/knowledge-graph", label: "Knowledge Graph", icon: Network, roles: ["admin", "analyst", "viewer"],
    tooltip: "Actor-location relationship network extracted from the entire intelligence corpus.",
  },
  {
    path: "/alerts", label: "Alerts", icon: Bell, roles: ["admin", "analyst", "viewer"],
    tooltip: "CRITICAL and HIGH severity items only. ACK button marks each alert as reviewed.",
  },
  {
    path: "/keywords", label: "Keyword Engine", icon: Key, roles: ["admin", "analyst", "viewer"],
    tooltip: "AI-managed keyword bank driving intelligence detection. Add keywords manually or via AI refresh.",
  },
  {
    path: "/training", label: "Training & Feedback", icon: Brain, roles: ["admin", "analyst", "viewer"],
    tooltip: "Rate articles 1-6 to shape AI priorities. Upload URLs/documents to the training pipeline.",
  },
  {
    path: "/upload", label: "Manual Int Uploads", icon: Upload, roles: ["admin", "analyst", "viewer"],
    tooltip: "Upload PDFs/DOCX, analyze article URLs with AI, or add items directly to the intelligence feed.",
  },
  {
    path: "/reports", label: "Reports", icon: FileText, roles: ["admin", "analyst", "viewer"],
    tooltip: "Generate and download PDF reports — Regional Threat Summary, Cross-Border SITREP or Custom.",
  },
  {
    path: "/user-management", label: "User Management", icon: Users, roles: ["admin"],
    tooltip: "Admin only — create, deactivate and reset passwords for Analyst and Viewer accounts.",
  },
  {
    path: "/user-analytics", label: "User Activity Analytics", icon: BarChart3, roles: ["admin"],
    tooltip: "Admin only — weekly logins, ratings and active hours by user, with A3 PDF and CSV export.",
  },
  {
    path: "/admin", label: "API & Pipeline Monitor", icon: Activity, roles: ["admin"],
    tooltip: "Admin only — live API spend (Anthropic + Gemini + OpenAI) and filter cascade funnel stats.",
  },
  {
    path: "/settings", label: "Settings", icon: Settings, roles: ["admin"],
    tooltip: "Admin only — configure retention window, feedback bias, RSS feeds and local database setup.",
  },
  {
    path: "/updates", label: "Platform Updates", icon: Megaphone, roles: ["admin", "analyst", "viewer"],
    tooltip: "Full version history and update notifications. Admins can publish new update announcements.",
  },
  {
    path: "/handbook", label: "User Handbook", icon: BookOpen, roles: ["admin", "analyst", "viewer"],
    tooltip: "Complete user guide covering every feature, role permission and AI pipeline detail.",
  },
];

// Menu groups, in display order. A group with no label is the help strip at
// the bottom. Items a role cannot see are dropped; empty groups are hidden.
const NAV_GROUPS = [
  { label: "Daily work", paths: ["/", "/alerts", "/feed", "/cross-border"] },
  { label: "Analysis", paths: ["/faultlines", "/trends", "/patterns", "/knowledge-graph"] },
  { label: "Briefs and reports", paths: ["/daily-brief", "/reports", "/report-agent"] },
  { label: "Tools and admin", paths: ["/upload", "/keywords", "/training", "/user-management", "/user-analytics", "/admin", "/settings"] },
  { label: null, paths: ["/updates", "/handbook"] },
];

// Paths that show a "New" badge until user has logged in 3+ times
const NEW_BADGE_PATHS = ["/reports", "/updates", "/trends", "/daily-brief", "/faultlines"];
const NEW_BADGE_LOGIN_THRESHOLD = 3;

function useLoginCount(username) {
  if (!username) return 0;
  try { return parseInt(localStorage.getItem(`rd_login_count_${username}`) || "0", 10); } catch { return 0; }
}

export default function Layout({ children, alertCount = 0, onSearch, notifUnreadCount = 0, onResetNotifUnread }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchVal, setSearchVal] = useState("");
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();
  const { user, logout, session } = useAuth();
  const { viewIod, setViewIod } = useAdminIod();
  const { startTour, resetTour } = useTour();
  const [serverDown, setServerDown] = useState(false);
  useEffect(() => {
    const down = () => setServerDown(true);
    const up = () => setServerDown(false);
    window.addEventListener("rd-server-down", down);
    window.addEventListener("rd-server-up", up);
    return () => {
      window.removeEventListener("rd-server-down", down);
      window.removeEventListener("rd-server-up", up);
    };
  }, []);

  const userRole = user?.role || "viewer";
  const navGroups = NAV_GROUPS.map((g) => ({
    ...g,
    items: g.paths
      .map((p) => ALL_NAV_ITEMS.find((item) => item.path === p))
      .filter((item) => item && item.roles.includes(userRole)),
  })).filter((g) => g.items.length > 0);

  const loginCount = useLoginCount(user?.username);
  const showNewBadge = loginCount < NEW_BADGE_LOGIN_THRESHOLD;
  const badgeMap = Object.fromEntries(NEW_BADGE_PATHS.map(p => [p, { show: showNewBadge }]));

  const handleSearch = (e) => {
    e.preventDefault();
    if (onSearch) onSearch(searchVal);
  };

  const SidebarContent = () => (
    <nav className="flex flex-col gap-0 mt-1 px-2 overflow-y-auto min-h-0" data-testid="sidebar-nav" data-tour="sidebar-nav">
      {navGroups.map((group) => (
      <div key={group.label || "help"} data-testid={`nav-group-${(group.label || "help").toLowerCase().replace(/\s+/g, "-")}`}
        className={group.label ? "" : "mt-2 pt-1 border-t border-border"}>
      {group.label && (collapsed
        ? <div className="mx-2 my-2 border-t border-border" />
        : <p className="px-3 pt-3 pb-1 text-[10px] uppercase tracking-[0.15em] text-muted-foreground/70 font-mono">{group.label}</p>)}
      {group.items.map((item) => {
        const Icon = item.icon;
        const isActive = location.pathname === item.path;
        const badge = badgeMap[item.path];
        return (
          <Tip key={item.path} text={item.tooltip || item.label} side="right">
          <Link
            to={item.path}
            data-testid={`nav-${item.label.toLowerCase().replace(/\s+/g, '-')}`}
            onClick={() => setMobileOpen(false)}
            className={`sidebar-nav-item ${isActive ? "active" : "text-muted-foreground"}`}
          >
            <Icon size={18} />
            {!collapsed && <span>{item.label}</span>}
            {badge?.show && !collapsed && (
              <span className="ml-auto text-[9px] font-bold uppercase tracking-wider text-emerald-400 animate-pulse" data-testid={`new-badge-${item.path.slice(1)}`}>
                New
              </span>
            )}
            {badge?.show && collapsed && (
              <span className="absolute top-0 right-0 w-2 h-2 bg-emerald-400 rounded-full animate-pulse" />
            )}
            {item.path === "/alerts" && alertCount > 0 && !collapsed && !badge?.show && (
              <Badge className="ml-auto severity-critical text-[10px] rounded-none px-1.5" data-testid="alert-count-badge">
                {alertCount}
              </Badge>
            )}
          </Link>
          </Tip>
        );
      })}
      </div>
      ))}
    </nav>
  );

  return (
    <div className="flex h-screen overflow-hidden" data-testid="app-layout">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden md:flex flex-col border-r border-border bg-card transition-all duration-100 ${collapsed ? "w-16" : "w-60"}`}
        data-testid="sidebar"
      >
        {/* Logo */}
        <div className="flex items-center gap-2 px-3 py-4 border-b border-border">
          <Shield size={24} className="text-primary shrink-0" />
          {!collapsed && (
            <div>
              <h1 className="text-lg font-bold uppercase tracking-wider font-['Barlow_Condensed']" data-testid="app-title">
                Rhino Drishti
              </h1>
              <p className="text-[10px] uppercase tracking-[0.2em] text-muted-foreground font-mono">
                NER Intel Platform
              </p>
            </div>
          )}
        </div>

        <SidebarContent />

        {/* Collapse toggle */}
        <div className="mt-auto p-2 border-t border-border">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setCollapsed(!collapsed)}
            className="w-full justify-center"
            data-testid="sidebar-toggle"
          >
            {collapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
          </Button>
        </div>
      </aside>

      {/* Mobile sidebar overlay */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 md:hidden">
          <div className="absolute inset-0 bg-black/60" onClick={() => setMobileOpen(false)} />
          <aside className="absolute left-0 top-0 h-full w-64 bg-card border-r border-border z-10">
            <div className="flex items-center justify-between px-3 py-4 border-b border-border">
              <div className="flex items-center gap-2">
                <Shield size={24} className="text-primary" />
                <h1 className="text-lg font-bold uppercase tracking-wider font-['Barlow_Condensed']">
                  Rhino Drishti
                </h1>
              </div>
              <Button variant="ghost" size="sm" onClick={() => setMobileOpen(false)} data-testid="mobile-close">
                <X size={18} />
              </Button>
            </div>
            <SidebarContent />
          </aside>
        </div>
      )}

      {/* Main content */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Top bar */}
        <header className="flex items-center gap-3 px-4 py-3 border-b border-border bg-card" data-testid="top-bar">
          <Button
            variant="ghost"
            size="sm"
            className="md:hidden"
            onClick={() => setMobileOpen(true)}
            data-testid="mobile-menu-btn"
          >
            <Menu size={20} />
          </Button>

          <div className="flex items-center gap-2 text-muted-foreground">
            <Activity size={16} className="text-primary animate-pulse" />
            <span className="text-xs font-mono uppercase tracking-wider hidden sm:inline">Live Monitoring</span>
          </div>

          <form onSubmit={handleSearch} className="flex-1 max-w-md mx-auto" data-testid="search-form">
            <div className="relative">
              <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
              <Input
                placeholder="Search intelligence..."
                value={searchVal}
                onChange={(e) => setSearchVal(e.target.value)}
                className="pl-9 bg-background/50 border-input rounded-none text-sm"
                data-testid="search-input"
              />
            </div>
          </form>

          <div className="flex items-center gap-2">
            <Tip text="Toggle dark / light theme" side="bottom">
              <Button
                variant="ghost"
                size="sm"
                onClick={toggleTheme}
                data-testid="theme-toggle"
                className="text-muted-foreground hover:text-foreground"
              >
                {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
              </Button>
            </Tip>

            <NotificationBell unreadCount={notifUnreadCount} onResetUnread={onResetNotifUnread} />

            {/* Tour button — visible to all users */}
            <Tip text="Start guided walkthrough for this page" side="bottom">
              <Button
                variant="ghost"
                size="sm"
                onClick={startTour}
                className="text-muted-foreground hover:text-primary"
                data-testid="tour-btn"
              >
                <HelpCircle size={16} />
              </Button>
            </Tip>

            {/* Reset all tours — admin only */}
            {user?.role === "admin" && (
              <Tip text="Reset all page tours (re-enables auto-walkthrough on every page)" side="bottom">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => { resetTour(); startTour(); }}
                  className="text-muted-foreground hover:text-amber-400"
                  data-testid="reset-tour-btn"
                >
                  <RotateCcw size={14} />
                </Button>
              </Tip>
            )}

            {/* Admin IOD switcher */}
            {user?.role === "admin" && (
              <Tip text="View any collection centre's Faultlines, PAOIs and Dashboard without switching login" side="bottom">
                <select
                  value={viewIod}
                  onChange={(e) => setViewIod(e.target.value)}
                  className="h-7 text-[10px] font-mono uppercase tracking-wider bg-muted/30 border border-border px-1.5 focus:outline-none focus:border-primary"
                  data-testid="admin-iod-switcher"
                >
                  <option value="">Viewing: {user.iod || "IOD-1"}</option>
                  <option value="IOD-1">IOD-1</option>
                  <option value="IOD-4">IOD-4</option>
                  <option value="IOD-5">IOD-5</option>
                  <option value="IOD-CIJ">IOD-CIJ</option>
                </select>
              </Tip>
            )}

            {/* User info + Logout */}
            {user && (
              <div className="flex items-center gap-2 ml-1 pl-2 border-l border-border">
                <div className="hidden sm:block text-right">
                  <p className="text-xs font-mono leading-tight" data-testid="user-display-name">{user.name || user.username}</p>
                  <p className="text-[9px] uppercase tracking-widest text-muted-foreground">{user.role}</p>
                </div>
                <Tip text="Log out of Rhino Drishti" side="bottom">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={logout}
                    className="text-muted-foreground hover:text-red-400"
                    data-testid="logout-btn"
                  >
                    <LogOut size={16} />
                  </Button>
                </Tip>
              </div>
            )}
          </div>
        </header>

        {/* Content */}
        <main className="flex-1 overflow-y-auto p-4 md:p-6" data-testid="main-content">
          <div className="max-w-[1600px] mx-auto">
            {serverDown && (
              <div className="mb-4 flex items-center gap-2 p-3 border border-amber-500/40 bg-amber-500/5 text-amber-400 text-xs" role="status" data-testid="server-waking-banner">
                <RotateCcw size={13} className="animate-spin shrink-0" />
                Server waking up. You are still logged in; panels will fill in as soon as it answers (usually under a minute).
              </div>
            )}
            {session?.state !== "ok" && session?.expiresAt && (
              <div
                className={`mb-4 flex items-center gap-2 p-3 border text-xs ${
                  session.state === "expired"
                    ? "border-red-500/40 bg-red-500/5 text-red-400"
                    : "border-amber-500/40 bg-amber-500/5 text-amber-400"
                }`}
                role="alert"
                data-testid="session-expiry-banner"
              >
                <span>
                  {session.state === "expired"
                    ? "Your login has expired. Anything you try may be refused until you sign in again."
                    : `Your login ends at ${formatIST(new Date(session.expiresAt))}. Save your work, then sign in again.`}
                </span>
                <button onClick={logout} className="ml-auto underline underline-offset-2 shrink-0">Sign in again</button>
              </div>
            )}
            <PageErrorBoundary resetKey={location.pathname}>{children}</PageErrorBoundary>
          </div>
        </main>
      </div>
    </div>
  );
}
