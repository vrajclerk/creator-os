export type InputType = "idea" | "url" | "notes" | "trend" | "existing_content";
export type IdeaStatus = "inbox" | "triaged" | "converted" | "archived";
export type ProjectStatus =
  | "research_pending"
  | "researching"
  | "brief_ready"
  | "generating"
  | "in_review"
  | "completed"
  | "archived";

export type ClaimClassification =
  | "verified"
  | "partially_verified"
  | "opinion"
  | "personal_experience"
  | "unverified";

export interface DashboardSummary {
  ideas_in_inbox: number;
  projects_research_pending: number;
  projects_brief_ready: number;
  recent_failed_jobs: number;
}

export interface Idea {
  id: string;
  user_id: string;
  input_type: InputType;
  raw_input: string;
  normalized_url: string | null;
  title: string | null;
  tags: string[];
  status: IdeaStatus;
  duplicate_warning: boolean;
  existing_duplicate_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface MasterBrief {
  topic: string;
  angle: string;
  audience: string[];
  content_objective: "educate" | "story" | "opinion" | "discussion";
  technical_depth: "beginner" | "intermediate" | "advanced";
  key_insights: string[];
  verified_facts: Array<{ claim: string; source_ids: string[]; confidence: number }>;
  opinions: string[];
  personal_experience: { provided_by_user: boolean; details: string | null };
  limitations: string[];
  keywords: string[];
  internal_link_candidates: string[];
  source_ids: string[];
}

export interface ContentProject {
  id: string;
  user_id: string;
  idea_id: string | null;
  title: string;
  topic: string;
  personal_experience: string | null;
  master_brief: MasterBrief | null;
  master_brief_version: number;
  status: ProjectStatus;
  created_at: string;
  updated_at: string;
}

export interface ResearchSource {
  id: string;
  research_run_id: string;
  url: string;
  normalized_url: string;
  title: string | null;
  publisher: string | null;
  retrieved_at: string;
  reliability_category: string;
  content_hash: string | null;
}

export interface VerifiedClaim {
  id: string;
  research_run_id: string;
  claim_text: string;
  classification: ClaimClassification;
  confidence: number | null;
  human_verified: boolean;
  notes: string | null;
  source_ids: string[];
}

export interface ResearchRun {
  id: string;
  project_id: string;
  job_id: string | null;
  status: string;
  query: string | null;
  started_at: string | null;
  completed_at: string | null;
  error_message: string | null;
  created_at: string;
  sources: ResearchSource[];
  claims: VerifiedClaim[];
}

export interface JobStatusResponse {
  id: string;
  job_type: string;
  project_id: string | null;
  variant_id: string | null;
  status: "queued" | "running" | "succeeded" | "failed" | "cancelled" | "dead_letter";
  attempts: number;
  max_attempts: number;
  result: Record<string, unknown> | null;
  last_error: string | null;
  error_class: string | null;
  created_at: string;
  updated_at: string;
}
