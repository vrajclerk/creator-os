import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { apiRequest } from "../../services/apiClient";
import type { ContentProject, DashboardSummary } from "../../types/api";

export function DashboardPage() {
  const summaryQuery = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => apiRequest<DashboardSummary>("/dashboard"),
  });

  const projectsQuery = useQuery({
    queryKey: ["projects"],
    queryFn: () =>
      apiRequest<{ items: ContentProject[]; total: number }>("/projects?limit=10"),
  });

  const summary = summaryQuery.data;

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-white">Editorial Dashboard</h1>
          <p className="text-sm text-slate-400">
            Track raw ideas, active research, master briefs, and background job health.
          </p>
        </div>
        <Link
          to="/ideas"
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500"
        >
          + Quick Idea
        </Link>
      </header>

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Ideas in Inbox" value={summary?.ideas_in_inbox ?? 0} />
        <StatCard label="Research Pending" value={summary?.projects_research_pending ?? 0} />
        <StatCard label="Briefs Ready" value={summary?.projects_brief_ready ?? 0} />
        <StatCard
          label="Recent Failed Jobs"
          value={summary?.recent_failed_jobs ?? 0}
          highlight={(summary?.recent_failed_jobs ?? 0) > 0}
        />
      </section>

      <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
        <h2 className="text-base font-medium text-white">Recent Content Projects</h2>
        {projectsQuery.isLoading && (
          <p className="mt-3 text-sm text-slate-400">Loading projects...</p>
        )}
        {projectsQuery.error && (
          <p className="mt-3 text-sm text-rose-400">
            Failed to load projects. Ensure the FastAPI server is running.
          </p>
        )}
        {projectsQuery.data?.items.length === 0 && (
          <p className="mt-3 text-sm text-slate-400">
            No projects yet. Submit an idea in the Idea Inbox to start your first project.
          </p>
        )}
        <ul className="mt-4 divide-y divide-slate-800">
          {projectsQuery.data?.items.map((project) => (
            <li key={project.id} className="flex items-center justify-between py-3">
              <div>
                <Link
                  to={`/projects/${project.id}`}
                  className="font-medium text-indigo-300 hover:underline"
                >
                  {project.title}
                </Link>
                <p className="text-xs text-slate-400">{project.topic}</p>
              </div>
              <span className="rounded-full bg-slate-800 px-2.5 py-1 text-xs text-slate-300">
                {project.status}
              </span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function StatCard({
  label,
  value,
  highlight = false,
}: {
  label: string;
  value: number;
  highlight?: boolean;
}) {
  return (
    <div
      className={`rounded-xl border p-4 ${
        highlight
          ? "border-rose-500/40 bg-rose-950/20"
          : "border-slate-800 bg-slate-900/60"
      }`}
    >
      <div className="text-xs text-slate-400">{label}</div>
      <div className="mt-1 text-2xl font-semibold text-white">{value}</div>
    </div>
  );
}
