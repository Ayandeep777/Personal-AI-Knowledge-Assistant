import type {
  HealthResponse,
  InsightsDashboardResponse,
  QueryResponse,
  RagMode,
  SourceRecord,
  SourceType,
} from "./types";

const BASE = "/api";

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const text = await res.text();
    let msg = text;
    try {
      const parsed = JSON.parse(text);
      if (parsed.detail) msg = parsed.detail;
    } catch {
      // keep raw text
    }
    throw new Error(msg || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export async function fetchHealth(): Promise<HealthResponse> {
  return handleJson<HealthResponse>(await fetch(`${BASE}/health`));
}

export async function fetchSources(sourceType?: SourceType | "all"): Promise<SourceRecord[]> {
  const qs = sourceType && sourceType !== "all" ? `?source_type=${sourceType}` : "";
  return handleJson<SourceRecord[]>(await fetch(`${BASE}/sources${qs}`));
}

export async function deleteSource(sourceId: string): Promise<void> {
  await handleJson(await fetch(`${BASE}/sources/${encodeURIComponent(sourceId)}`, { method: "DELETE" }));
}

export async function queryAssistant(params: {
  question: string;
  top_k?: number;
  source_types?: SourceType[];
  mode?: RagMode;
}): Promise<QueryResponse> {
  return handleJson<QueryResponse>(
    await fetch(`${BASE}/query`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(params),
    })
  );
}

export async function ingestText(params: {
  title: string;
  source_type: SourceType;
  content: string;
  author?: string;
  date?: string;
}): Promise<{ source: SourceRecord; chunks_added: number; deduplicated: boolean }> {
  return handleJson(
    await fetch(`${BASE}/ingest/text`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(params),
    })
  );
}

export async function ingestFile(
  file: File,
  sourceType: SourceType
): Promise<{ source: SourceRecord; chunks_added: number; deduplicated: boolean }> {
  const form = new FormData();
  form.append("file", file);
  form.append("source_type", sourceType);
  return handleJson(
    await fetch(`${BASE}/ingest/file`, {
      method: "POST",
      body: form,
    })
  );
}

export async function fetchInsights(): Promise<InsightsDashboardResponse> {
  return handleJson<InsightsDashboardResponse>(await fetch(`${BASE}/insights`));
}

export async function resetSampleData(): Promise<void> {
  await handleJson(await fetch(`${BASE}/reset-sample`, { method: "POST" }));
}
