import { NavLink, Outlet } from "react-router-dom";
import {
  BarChart3,
  BookOpen,
  Calendar,
  FolderKanban,
  Image,
  LayoutDashboard,
  Lightbulb,
  LogOut,
  Plug,
  Search,
  UserPen,
} from "lucide-react";
import { useAuth } from "../providers";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, active: true },
  { to: "/ideas", label: "Idea Inbox", icon: Lightbulb, active: true },
  { to: "/projects", label: "Research & Briefs", icon: Search, active: true },
  { to: "/studio", label: "Content Studio", icon: FolderKanban, active: false },
  { to: "/library", label: "Content Library", icon: BookOpen, active: false },
  { to: "/calendar", label: "Publishing Calendar", icon: Calendar, active: false },
  { to: "/media", label: "Media Library", icon: Image, active: false },
  { to: "/analytics", label: "Analytics", icon: BarChart3, active: false },
  { to: "/writing-profile", label: "Writing Profile", icon: UserPen, active: false },
  { to: "/integrations", label: "Integrations", icon: Plug, active: false },
];

export function AppShell() {
  const { session, signOut } = useAuth();

  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100">
      <aside className="flex w-64 flex-col border-r border-slate-800 bg-slate-900/70 p-4">
        <div className="mb-6 px-2">
          <div className="text-lg font-semibold tracking-tight text-white">CreatorOS</div>
          <p className="text-xs text-slate-400">Personal Content Operating System</p>
        </div>

        <nav className="flex-1 space-y-1" aria-label="Primary Navigation">
          {NAV_ITEMS.map(({ to, label, icon: Icon, active }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `flex items-center justify-between rounded-lg px-3 py-2 text-sm transition ${
                  isActive
                    ? "bg-indigo-600/20 text-indigo-300 font-medium"
                    : "text-slate-300 hover:bg-slate-800 hover:text-white"
                }`
              }
            >
              <span className="flex items-center gap-2.5">
                <Icon className="h-4 w-4" />
                {label}
              </span>
              {!active && (
                <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-400">
                  Soon
                </span>
              )}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-slate-800 pt-4">
          <div className="truncate px-2 text-xs text-slate-400">
            {session?.user.email ?? "Local / Test Session"}
          </div>
          {session && (
            <button
              type="button"
              onClick={() => void signOut()}
              className="mt-2 flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign out
            </button>
          )}
        </div>
      </aside>

      <main className="flex-1 overflow-y-auto p-6 md:p-8">
        <Outlet />
      </main>
    </div>
  );
}
