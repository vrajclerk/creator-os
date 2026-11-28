import { useEffect } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest } from "../services/apiClient";
import type { JobStatusResponse } from "../types/api";

export function useJobPolling(
  jobId: string | null,
  onSuccess?: (job: JobStatusResponse) => void
) {
  const queryClient = useQueryClient();

  const query = useQuery({
    queryKey: ["job", jobId],
    queryFn: () => apiRequest<JobStatusResponse>(`/jobs/${jobId}`),
    enabled: Boolean(jobId),
    refetchInterval: (q) => {
      const status = q.state.data?.status;
      if (!status || status === "queued" || status === "running") {
        return 2000;
      }
      return false;
    },
  });

  useEffect(() => {
    const job = query.data;
    if (!job) return;
    if (job.status === "succeeded") {
      if (job.project_id) {
        void queryClient.invalidateQueries({ queryKey: ["project", job.project_id] });
        void queryClient.invalidateQueries({ queryKey: ["research", job.project_id] });
      }
      onSuccess?.(job);
    }
  }, [query.data, queryClient, onSuccess]);

  return query;
}
