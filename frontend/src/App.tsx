import { Link, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import ProtectedRoute from "./components/ProtectedRoute";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Onboarding from "./pages/Onboarding";
import OverviewPage from "./pages/Overview";
import ProfilePage from "./pages/ProfilePage";
import GitHubPage from "./pages/GitHubPage";
import StartupsPage from "./pages/StartupsPage";
import StartupDetailPage from "./pages/StartupDetailPage";
import MatchesPage from "./pages/MatchesPage";
import JobsPage from "./pages/JobsPage";
import HiddenOpportunitiesPage from "./pages/HiddenOpportunitiesPage";
import FoundersPage from "./pages/FoundersPage";
import EmailStudioPage from "./pages/EmailStudioPage";
import SentEmailsPage from "./pages/SentEmailsPage";
import NotificationsPage from "./pages/NotificationsPage";
import SettingsPage from "./pages/SettingsPage";
import { Button } from "./components/ui";

function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-ink-950 px-4 text-center">
      <p className="text-6xl font-bold text-brand-400">404</p>
      <h1 className="text-xl font-semibold text-slate-100">Page not found</h1>
      <p className="max-w-sm text-sm text-slate-400">The page you were looking for does not exist or was moved.</p>
      <Link to="/">
        <Button>Back to overview</Button>
      </Link>
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route
        path="/onboarding"
        element={
          <ProtectedRoute>
            <Onboarding />
          </ProtectedRoute>
        }
      />
      <Route
        element={
          <ProtectedRoute>
            <Layout />
          </ProtectedRoute>
        }
      >
        <Route index element={<OverviewPage />} />
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/github" element={<GitHubPage />} />
        <Route path="/startups" element={<StartupsPage />} />
        <Route path="/startups/:id" element={<StartupDetailPage />} />
        <Route path="/matches" element={<MatchesPage />} />
        <Route path="/jobs" element={<JobsPage />} />
        <Route path="/hidden-opportunities" element={<HiddenOpportunitiesPage />} />
        <Route path="/founders" element={<FoundersPage />} />
        <Route path="/email-studio" element={<EmailStudioPage />} />
        <Route path="/email-studio/:id" element={<EmailStudioPage />} />
        <Route path="/sent-emails" element={<SentEmailsPage />} />
        <Route path="/notifications" element={<NotificationsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
