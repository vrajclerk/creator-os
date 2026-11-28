import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppProviders, useAuth } from "./app/providers";
import { AppShell } from "./app/layout/AppShell";
import { LoginPage } from "./features/auth/LoginPage";
import { DashboardPage } from "./features/dashboard/DashboardPage";
import { IdeaInboxPage } from "./features/ideas/IdeaInboxPage";
import {
  ProjectWorkspacePage,
  ProjectsIndexPage,
} from "./features/research/ProjectWorkspacePage";

function PlaceholderPage({ title, phase }: { title: string; phase: string }) {
  return (
    <div className="mx-auto max-w-3xl rounded-xl border border-slate-800 bg-slate-900/50 p-6">
      <h1 className="text-xl font-semibold text-white">{title}</h1>
      <p className="mt-2 text-sm text-slate-400">
        Scheduled for {phase} per implementation sequence.
      </p>
    </div>
  );
}

function AppRoutes() {
  const { session, loading, isConfigured } = useAuth();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-950 text-sm text-slate-400">
        Checking session...
      </div>
    );
  }

  if (isConfigured && !session) {
    return <LoginPage />;
  }

  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/ideas" element={<IdeaInboxPage />} />
        <Route path="/projects" element={<ProjectsIndexPage />} />
        <Route path="/projects/:projectId" element={<ProjectWorkspacePage />} />
        <Route path="/studio" element={<PlaceholderPage title="Content Studio" phase="Phase 2" />} />
        <Route path="/library" element={<PlaceholderPage title="Content Library" phase="Phase 4" />} />
        <Route path="/calendar" element={<PlaceholderPage title="Publishing Calendar" phase="Phase 5" />} />
        <Route path="/media" element={<PlaceholderPage title="Media Library" phase="Phase 3" />} />
        <Route path="/analytics" element={<PlaceholderPage title="Analytics" phase="Phase 6" />} />
        <Route path="/writing-profile" element={<PlaceholderPage title="Writing Profile" phase="Phase 4" />} />
        <Route path="/integrations" element={<PlaceholderPage title="Integrations" phase="Phase 5" />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

export function App() {
  return (
    <AppProviders>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AppProviders>
  );
}
export default App;
