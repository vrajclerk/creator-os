import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest } from "../../services/apiClient";
import { useJobPolling } from "../../hooks/useJobPolling";
import type { ContentProject, MasterBrief, ResearchRun } from "../../types/api";

export function ProjectsIndexPage() {
  const projectsQuery = useQuery({
    queryKey: ["projects"],
    queryFn: () =>
      apiRequest<{ items: ContentProject[]; total: number }>("/projects?limit=50"),
  });

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <header>
        <h1 className="text-2xl font-semibold text-white">Research & Master Briefs</h1>
        <p className="text-sm text-slate-400">
          Select a project to inspect sources, verify claims, and edit its Master Brief.
        </p>
      </header>
      <div className="space-y-3">
        {projectsQuery.data?.items.map((p) => (
          <Link
            key={p.id}
            to={`/projects/${p.id}`}
            className="block rounded-xl border border-slate-800 bg-slate-900/50 p-4 hover:border-indigo-500/50"
          >
            <div className="flex items-center justify-between">
              <span className="font-medium text-white">{p.title}</span>
              <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-slate-300">
                {p.status}
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-400">{p.topic}</p>
          </Link>
        ))}
      </div>
    </div>
  );
}

export function ProjectWorkspacePage() {
  const { projectId = "" } = useParams();
  const queryClient = useQueryClient();
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [briefDraft, setBriefDraft] = useState<string>("");

  const projectQuery = useQuery({
    queryKey: ["project", projectId],
    queryFn: async () => {
      const p = await apiRequest<ContentProject>(`/projects/${projectId}`);
      if (p.master_brief) {
        setBriefDraft(JSON.stringify(p.master_brief, null, 2));
      }
      return p;
    },
    enabled: Boolean(projectId),
  });

  const researchQuery = useQuery({
    queryKey: ["research", projectId],
    queryFn: () => apiRequest<ResearchRun | null>(`/projects/${projectId}/research`),
    enabled: Boolean(projectId),
  });

  const jobQuery = useJobPolling(activeJobId, () => {
    setActiveJobId(null);
  });

  const startResearch = useMutation({
    mutationFn: () =>
      apiRequest<{ job_id: string }>(`/projects/${projectId}/research`, {
        method: "POST",
        body: JSON.stringify({ include_web_search: true }),
      }),
    onSuccess: (res) => setActiveJobId(res.job_id),
  });

  const generateBrief = useMutation({
    mutationFn: () =>
      apiRequest<{ job_id: string }>(`/projects/${projectId}/brief/generate`, {
        method: "POST",
      }),
    onSuccess: (res) => setActiveJobId(res.job_id),
  });

  const toggleClaimVerified = useMutation({
    mutationFn: ({ claimId, humanVerified }: { claimId: string; humanVerified: boolean }) =>
      apiRequest(`/claims/${claimId}`, {
        method: "PATCH",
        body: JSON.stringify({ human_verified: humanVerified }),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["research", projectId] });
    },
  });

  const saveBrief = useMutation({
    mutationFn: () => {
      const parsed = JSON.parse(briefDraft) as MasterBrief;
      return apiRequest<ContentProject>(`/projects/${projectId}/brief`, {
        method: "PATCH",
        body: JSON.stringify({ master_brief: parsed }),
      });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["project", projectId] });
    },
  });

  const project = projectQuery.data;
  const research = researchQuery.data;

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-white">
            {project?.title ?? "Loading Project..."}
          </h1>
          <p className="text-sm text-slate-400">{project?.topic}</p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => startResearch.mutate()}
            disabled={startResearch.isPending}
            className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-xs font-medium text-white hover:bg-slate-700"
          >
            Run Research
          </button>
          <button
            type="button"
            onClick={() => generateBrief.mutate()}
            disabled={generateBrief.isPending}
            className="rounded-lg bg-indigo-600 px-3 py-2 text-xs font-medium text-white hover:bg-indigo-500"
          >
            Generate Master Brief
          </button>
        </div>
      </header>

      {jobQuery.data && (
        <div className="rounded-lg border border-indigo-500/40 bg-indigo-950/30 p-3 text-xs text-indigo-200">
          Job <code>{jobQuery.data.job_type}</code>: <strong>{jobQuery.data.status}</strong>
        </div>
      )}

      <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
        <h2 className="text-base font-medium text-white">Research Sources & Claims</h2>
        {!research && (
          <p className="mt-2 text-sm text-slate-400">
            No research run yet. Click &ldquo;Run Research&rdquo; to collect sources and extract claims.
          </p>
        )}
        {research && (
          <div className="mt-4 space-y-4">
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Sources ({research.sources.length})
              </h3>
              <ul className="mt-2 space-y-1.5 text-sm">
                {research.sources.map((src) => (
                  <li key={src.id} className="flex items-center justify-between gap-2">
                    <a
                      href={src.url}
                      target="_blank"
                      rel="noreferrer"
                      className="truncate text-indigo-300 hover:underline"
                    >
                      {src.title || src.url}
                    </a>
                    <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-slate-300">
                      {src.reliability_category}
                    </span>
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Claims ({research.claims.length})
              </h3>
              <ul className="mt-2 space-y-2">
                {research.claims.map((claim) => (
                  <li
                    key={claim.id}
                    className="flex items-start justify-between gap-4 rounded-lg border border-slate-800 bg-slate-950/60 p-3"
                  >
                    <div>
                      <p className="text-sm text-slate-100">{claim.claim_text}</p>
                      <div className="mt-1 flex items-center gap-2 text-xs">
                        <span
                          className={`rounded px-1.5 py-0.5 ${
                            claim.classification === "unverified"
                              ? "bg-amber-500/20 text-amber-300"
                              : "bg-emerald-500/20 text-emerald-300"
                          }`}
                        >
                          {claim.classification}
                        </span>
                        <span className="text-slate-400">
                          Sources: {claim.source_ids.length}
                        </span>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() =>
                        toggleClaimVerified.mutate({
                          claimId: claim.id,
                          humanVerified: !claim.human_verified,
                        })
                      }
                      className="rounded border border-slate-700 px-2.5 py-1 text-xs text-slate-200 hover:bg-slate-800"
                    >
                      {claim.human_verified ? "Verified by you" : "Mark Verified"}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </section>

      <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-medium text-white">
            Master Brief (v{project?.master_brief_version ?? 0})
          </h2>
          <button
            type="button"
            disabled={!briefDraft || saveBrief.isPending}
            onClick={() => saveBrief.mutate()}
            className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-700 disabled:opacity-40"
          >
            Save Brief Edits
          </button>
        </div>
        <textarea
          aria-label="Master Brief JSON"
          rows={12}
          value={briefDraft}
          onChange={(e) => setBriefDraft(e.target.value)}
          placeholder="Generate a Master Brief to review and edit structured insights..."
          className="mt-3 w-full rounded-lg border border-slate-800 bg-slate-950 p-3 font-mono text-xs text-slate-200"
        />
      </section>
    </div>
  );
}
