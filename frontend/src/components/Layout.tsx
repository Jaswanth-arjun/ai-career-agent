import { useState } from "react";
import { NavLink, Outlet, useNavigate, Navigate } from "react-router-dom";
import {
  Bell,
  Briefcase,
  Eye,
  Github,
  LayoutDashboard,
  LogOut,
  Mail,
  Menu,
  Moon,
  Rocket,
  Send,
  Settings as SettingsIcon,
  Sparkles,
  Sun,
  UserRound,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { cn, initials } from "../lib/format";

const NAV = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/profile", label: "My Profile", icon: UserRound },
  { to: "/github", label: "GitHub Intelligence", icon: Github },
  { to: "/startups", label: "Startup Discovery", icon: Rocket },
  { to: "/matches", label: "Best Matches", icon: Sparkles },
  { to: "/jobs", label: "Active Job Openings", icon: Briefcase },
  { to: "/hidden-opportunities", label: "Hidden Opportunities", icon: Eye },
  { to: "/founders", label: "Founder Contacts", icon: Users },
  { to: "/email-studio", label: "Email Studio", icon: Mail },
  { to: "/sent-emails", label: "Sent Emails", icon: Send },
  { to: "/notifications", label: "Notifications", icon: Bell },
  { to: "/settings", label: "Settings", icon: SettingsIcon },
];

export default function Layout() {
  const { user, unread, logout } = useAuth();
  const { theme, toggle } = useTheme();
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();

  if (user && !user.onboarding_completed) {
    return <Navigate to="/onboarding" replace />;
  }

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const sidebar = (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-2.5 px-5 py-5">
        <div className="rounded-xl bg-gradient-to-br from-brand-500 to-violet-600 p-2 text-white shadow-glow">
          <Rocket className="h-5 w-5" />
        </div>
        <div>
          <p className="text-sm font-bold leading-tight text-slate-100">Career Agent</p>
          <p className="text-[11px] text-slate-500">Startups · Matching · Outreach</p>
        </div>
      </div>
      <nav className="flex-1 space-y-0.5 overflow-y-auto px-3 pb-4">
        {NAV.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            onClick={() => setOpen(false)}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm transition",
                isActive
                  ? "bg-brand-500/15 text-brand-200 shadow-[inset_2px_0_0_0_#46a6ff]"
                  : "text-slate-400 hover:bg-ink-800/70 hover:text-slate-100",
              )
            }
          >
            <item.icon className="h-4 w-4 shrink-0" />
            <span className="truncate">{item.label}</span>
            {item.to === "/notifications" && unread > 0 && (
              <span className="ml-auto rounded-full bg-brand-500 px-1.5 py-0.5 text-[10px] font-bold text-white">
                {unread}
              </span>
            )}
          </NavLink>
        ))}
      </nav>
      <div className="border-t border-ink-700/60 p-3">
        <div className="flex items-center gap-2.5 rounded-xl px-2 py-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-brand-500 to-violet-600 text-xs font-bold text-white">
            {initials(user?.full_name)}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-xs font-semibold text-slate-200">{user?.full_name}</p>
            <p className="truncate text-[11px] text-slate-500">{user?.email}</p>
          </div>
          <button
            onClick={handleLogout}
            title="Sign out"
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-ink-800 hover:text-rose-300"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-ink-950">
      <aside className="hidden w-64 shrink-0 border-r border-ink-700/60 bg-ink-900/60 lg:block">
        {sidebar}
      </aside>

      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-black/70" onClick={() => setOpen(false)} />
          <aside className="absolute left-0 top-0 h-full w-72 border-r border-ink-700 bg-ink-900">
            <button
              onClick={() => setOpen(false)}
              className="absolute right-3 top-4 rounded-lg p-1 text-slate-400 hover:text-white"
            >
              <X className="h-5 w-5" />
            </button>
            {sidebar}
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-ink-700/60 bg-ink-950/80 px-4 backdrop-blur lg:px-6">
          <button
            onClick={() => setOpen(true)}
            className="rounded-lg p-2 text-slate-300 hover:bg-ink-800 lg:hidden"
          >
            <Menu className="h-5 w-5" />
          </button>
          <div className="hidden items-center gap-2 text-xs text-slate-500 sm:flex">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
            Multi-user workspace · data isolated per account
          </div>
          <div className="flex items-center gap-1.5">
            <button
              onClick={toggle}
              title="Toggle theme"
              className="rounded-lg p-2 text-slate-400 transition hover:bg-ink-800 hover:text-slate-100"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <button
              onClick={() => navigate("/notifications")}
              className="relative rounded-lg p-2 text-slate-400 transition hover:bg-ink-800 hover:text-slate-100"
              title="Notifications"
            >
              <Bell className="h-4 w-4" />
              {unread > 0 && (
                <span className="absolute right-1 top-1 h-1.5 w-1.5 rounded-full bg-brand-400" />
              )}
            </button>
            <button
              onClick={() => navigate("/settings")}
              className="ml-1 flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-brand-500 to-violet-600 text-xs font-bold text-white"
              title="Settings"
            >
              {initials(user?.full_name)}
            </button>
          </div>
        </header>
        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 lg:px-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
