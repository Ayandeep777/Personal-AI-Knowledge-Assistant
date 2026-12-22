export type SourceType = "note" | "document" | "email";
export type RagMode = "local" | "gemini" | "openai";

export interface Citation {
  index: number;
  chunk_id: string;
  source_id: string;
  source_type: SourceType;
  title: string;
  filename: string;
  date?: string | null;
  author?: string | null;
  snippet: string;
  score: number;
  vector_score: number;
  lexical_score: number;
  chunk_index: number;
}

export interface CrossSourceInsight {
  kind: "connection" | "conflict" | "action_item" | "timeline";
  title: string;
  detail: string;
  source_indices: number[];
}

export interface QueryResponse {
  question: string;
  answer: string;
  citations: Citation[];
  insights: CrossSourceInsight[];
  source_breakdown: Record<string, number>;
  mode_used: string;
  vector_backend: string;
  latency_ms: number;
  follow_up_questions: string[];
}

export interface SourceRecord {
  source_id: string;
  source_type: SourceType;
  title: string;
  filename: string;
  date?: string | null;
  author?: string | null;
  chunk_count: number;
  char_count: number;
  preview: string;
  content_hash: string;
}

export interface HealthResponse {
  status: string;
  vector_backend: string;
  configured_mode: string;
  available_modes: string[];
  source_count: number;
  chunk_count: number;
  source_breakdown: Record<string, number>;
}

export interface InsightsDashboardResponse {
  total_sources: number;
  total_chunks: number;
  source_breakdown: Record<string, number>;
  insights: CrossSourceInsight[];
  suggested_questions: string[];
  topics: { term: string; count: number }[];
}

export interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  content: string;
  response?: QueryResponse;
}
