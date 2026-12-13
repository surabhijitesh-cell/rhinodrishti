import { useState, useEffect, useCallback } from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route, useNavigate } from "react-router-dom";
import axios from "axios";
import { ThemeProvider } from "./components/ThemeProvider";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import { AdminIodProvider } from "./contexts/AdminIodContext";
import { UpdateNotificationProvider } from "./contexts/UpdateContext";
import ProtectedRoute from "./components/ProtectedRoute";
import Layout from "./components/Layout";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import IntelligenceFeed from "./pages/IntelligenceFeed";
import DailyBrief from "./pages/DailyBrief";
import Trends from "./pages/Trends";
import DocumentUpload from "./pages/DocumentUpload";
import Patterns from "./pages/Patterns";
import SettingsPage from "./pages/SettingsPage";
import KnowledgeGraph from "./pages/KnowledgeGraph";
import KeywordEngine from "./pages/KeywordEngine";
import Handbook from "./pages/Handbook";
import TrainingSummary from "./pages/TrainingSummary";
import CrossBorderWatch from "./pages/CrossBorderWatch";
import UserManagement from "./pages/UserManagement";
import UserAnalytics from "./pages/UserAnalytics";
import UpdatesPage from "./pages/UpdatesPage";
import ReportsPage from "./pages/ReportsPage";
import AdminMonitoring from "./pages/AdminMonitoring";
import ReportAgent from "./pages/ReportAgent";
import FaultlineIntelligence from "./pages/FaultlineIntelligence";
import FaultlineDetail from "./pages/FaultlineDetail";
import { Toaster } from "./components/ui/sonner";
import { TooltipProvider } from "./components/ui/tooltip";
import { TourProvider } from "./contexts/TourContext";
import AppTour from "./components/AppTour";
import { useNotifications } from "./hooks/useNotifications";
import PushPermissionPrompt from "./components/PushPermissionPrompt";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;
const ADMIN_ONLY = ["admin"];

function AppRoutes() {
  const [alertCount, setAlertCount] = useState(0);
  const [stats, setStats] = useState(null);
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();
  const {
    unreadCount: notifUnreadCount,
    setUnreadCount: setNotifUnreadCount,
    subscribe,
    pushSupported,
    pushSubscribed,
    isIOS,
    isStandalone,
  } = useNotifications();


  const fetchStats = useCallback(async () => {
    if (!isAuthenticated) return;
    try {
      const res = await axios.get(`${API}/dashboard/stats`);
      setStats(res.data);
      // Same "needs attention" count the Dashboard panel and Alerts page show.
      setAlertCount(res.data.open_alert_count ?? (res.data.critical_count + res.data.high_count));
    } catch (e) {
      console.error("Failed to fetch stats:", e);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    fetchStats();
    const interval = setInterval(fetchStats, 60000);
    return () => clearInterval(interval);
  }, [fetchStats]);

  const handleSearch = (query) => {
    if (query) {
      navigate(`/feed?search=${encodeURIComponent(query)}`);
    }
  };

  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route
        path="/*"
        element={
          <ProtectedRoute>
            <PushPermissionPrompt
              pushSupported={pushSupported}
              pushSubscribed={pushSubscribed}
              subscribe={subscribe}
              isIOS={isIOS}
              isStandalone={isStandalone}
            />
            <Layout
              alertCount={alertCount}
              onSearch={handleSearch}
              notifUnreadCount={notifUnreadCount}
              onResetNotifUnread={() => setNotifUnreadCount(0)}
            >
              <Routes>
                <Route path="/" element={<Dashboard stats={stats} api={API} />} />
                <Route path="/feed" element={<IntelligenceFeed key="feed" api={API} />} />
                <Route path="/cross-border" element={<CrossBorderWatch api={API} />} />
                <Route path="/daily-brief" element={<DailyBrief api={API} />} />
                <Route path="/trends" element={<Trends api={API} />} />
                <Route path="/weekly-trends" element={<Trends api={API} />} />
                <Route path="/patterns" element={<Patterns api={API} />} />
                <Route path="/knowledge-graph" element={<KnowledgeGraph api={API} />} />
                <Route path="/settings" element={<ProtectedRoute roles={ADMIN_ONLY}><SettingsPage api={API} /></ProtectedRoute>} />
                <Route path="/alerts" element={<IntelligenceFeed key="alerts" api={API} alertsOnly={true} />} />
                <Route path="/keywords" element={<KeywordEngine api={API} />} />
                <Route path="/training" element={<TrainingSummary api={API} />} />
                <Route path="/upload" element={<DocumentUpload api={API} />} />
                <Route path="/handbook" element={<Handbook api={API} />} />
                <Route path="/user-management" element={<ProtectedRoute roles={ADMIN_ONLY}><UserManagement api={API} /></ProtectedRoute>} />
                <Route path="/user-analytics" element={<ProtectedRoute roles={ADMIN_ONLY}><UserAnalytics api={API} /></ProtectedRoute>} />
                <Route path="/updates" element={<UpdatesPage api={API} />} />
                <Route path="/reports" element={<ReportsPage api={API} />} />
                <Route path="/admin" element={<ProtectedRoute roles={ADMIN_ONLY}><AdminMonitoring api={API} /></ProtectedRoute>} />
                <Route path="/report-agent" element={<ProtectedRoute roles={ADMIN_ONLY}><ReportAgent api={API} /></ProtectedRoute>} />
                <Route path="/faultlines" element={<FaultlineIntelligence api={API} />} />
                <Route path="/faultlines/:id" element={<FaultlineDetail api={API} />} />
              </Routes>
            </Layout>
          </ProtectedRoute>
        }
      />
    </Routes>
  );
}

function App() {
  return (
    <ThemeProvider>
      <TooltipProvider delayDuration={200}>
        <BrowserRouter>
          <AuthProvider api={API}>
            <AdminIodProvider>
              <UpdateNotificationProvider api={API}>
                <TourProvider>
                  <AppRoutes />
                  <AppTour />
                </TourProvider>
              </UpdateNotificationProvider>
            </AdminIodProvider>
          </AuthProvider>
        </BrowserRouter>
        <Toaster position="top-center" />
      </TooltipProvider>
    </ThemeProvider>
  );
}

export default App;
