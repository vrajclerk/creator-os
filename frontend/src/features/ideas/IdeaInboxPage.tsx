import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest } from "../../services/apiClient";
import type { ContentProject, Idea } from "../../types/api";

const ideaFormSchema = z.object({
  input_type: z.enum(["idea", "url", "notes", "trend", "existing_content"]),
  title: z.string().max(250).optional(),
  raw_input: z.string().min(1, "Enter an idea, URL, or note"),
  tags: z.string().optional(),
});

type IdeaFormValues = z.infer<typeof ideaFormSchema>;

export function IdeaInboxPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [duplicateAlert, setDuplicateAlert] = useState<string | null>(null);

  const ideasQuery = useQuery({
    queryKey: ["ideas"],
    queryFn: () => apiRequest<{ items: Idea[]; total: number }>("/ideas?limit=50"),
  });

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<IdeaFormValues>({
    resolver: zodResolver(ideaFormSchema),
    defaultValues: { input_type: "idea", raw_input: "", title: "", tags: "" },
  });

  const createIdea = useMutation({
    mutationFn: (values: IdeaFormValues) =>
      apiRequest<Idea>("/ideas", {
        method: "POST",
        body: JSON.stringify({
          input_type: values.input_type,
          title: values.title || null,
          raw_input: values.raw_input,
          tags: (values.tags || "")
            .split(",")
            .map((t) => t.trim())
            .filter(Boolean),
        }),
      }),
    onSuccess: (created) => {
      if (created.duplicate_warning) {
        setDuplicateAlert("Similar or duplicate idea already exists in your inbox.");
      } else {
        setDuplicateAlert(null);
      }
      reset();
      void queryClient.invalidateQueries({ queryKey: ["ideas"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const convertIdea = useMutation({
    mutationFn: (ideaId: string) =>
      apiRequest<ContentProject>(`/ideas/${ideaId}/convert`, {
        method: "POST",
        body: JSON.stringify({}),
      }),
    onSuccess: (project) => {
      void queryClient.invalidateQueries({ queryKey: ["ideas"] });
      void queryClient.invalidateQueries({ queryKey: ["projects"] });
      navigate(`/projects/${project.id}`);
    },
  });

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <header>
        <h1 className="text-2xl font-semibold text-white">Idea Inbox</h1>
        <p className="text-sm text-slate-400">
          Capture raw topics, reference URLs, or rough engineering notes before researching.
        </p>
      </header>

      <form
        onSubmit={handleSubmit((values) => createIdea.mutate(values))}
        className="space-y-4 rounded-xl border border-slate-800 bg-slate-900/60 p-5"
      >
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <label htmlFor="input_type" className="block text-xs font-medium text-slate-300">
              Input Type
            </label>
            <select
              id="input_type"
              {...register("input_type")}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            >
              <option value="idea">Raw Idea</option>
              <option value="url">Reference URL</option>
              <option value="notes">Rough Notes</option>
              <option value="trend">Trend</option>
              <option value="existing_content">Existing Content</option>
            </select>
          </div>
          <div className="sm:col-span-2">
            <label htmlFor="title" className="block text-xs font-medium text-slate-300">
              Working Title (optional)
            </label>
            <input
              id="title"
              type="text"
              {...register("title")}
              placeholder="e.g., Why PostgreSQL SKIP LOCKED replaced Redis in our side project"
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
          </div>
        </div>

        <div>
          <label htmlFor="raw_input" className="block text-xs font-medium text-slate-300">
            Idea / URL / Notes
          </label>
          <textarea
            id="raw_input"
            rows={3}
            {...register("raw_input")}
            placeholder="Paste a URL, debugging lesson, or topic notes..."
            className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
          {errors.raw_input && (
            <p className="mt-1 text-xs text-rose-400">{errors.raw_input.message}</p>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4">
          <input
            type="text"
            aria-label="Tags"
            {...register("tags")}
            placeholder="Tags (comma-separated: postgres, fastapi, aws)"
            className="w-full max-w-md rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
          />
          <button
            type="submit"
            disabled={createIdea.isPending}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-50"
          >
            {createIdea.isPending ? "Saving..." : "Add to Inbox"}
          </button>
        </div>

        {duplicateAlert && (
          <div role="status" className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-200">
            {duplicateAlert}
          </div>
        )}
      </form>

      <section className="space-y-3">
        <h2 className="text-base font-medium text-white">Captured Ideas</h2>
        {ideasQuery.data?.items.map((idea) => (
          <div
            key={idea.id}
            className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-800 bg-slate-900/50 p-4"
          >
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2">
                <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-indigo-300">
                  {idea.input_type}
                </span>
                <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-slate-400">
                  {idea.status}
                </span>
              </div>
              <p className="mt-1 font-medium text-white">
                {idea.title || idea.raw_input}
              </p>
              {idea.title && (
                <p className="mt-0.5 truncate text-xs text-slate-400">{idea.raw_input}</p>
              )}
            </div>
            <button
              type="button"
              disabled={convertIdea.isPending}
              onClick={() => convertIdea.mutate(idea.id)}
              className="rounded-lg border border-indigo-500/50 bg-indigo-500/10 px-3 py-1.5 text-xs font-medium text-indigo-200 hover:bg-indigo-500/20"
            >
              Start Project
            </button>
          </div>
        ))}
      </section>
    </div>
  );
}
