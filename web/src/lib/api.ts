// Client for the FastAPI backend (the "brain"). The UI runs on :3000, the API
// on :8000 — a different origin, which is why the API enables CORS.

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

export type DocumentSummary = {
  id: number;
  title: string | null;
  source_type: string;
  source: string;
  authors: string | null;
  published_date: string | null;
  page_count: number;
  content_hash: string;
  created_at: string;
};

export type Citation = {
  page_number: number;
  chunk_id: number;
  quoted_text: string;
};

export type ChatAnswer = {
  answer: string;
  declined: boolean;
  citations: Citation[];
  model: string;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  latency_ms: number;
  trace_id: number;
};

export async function listDocuments(): Promise<DocumentSummary[]> {
  const res = await fetch(`${API_BASE}/documents`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to load documents (${res.status})`);
  return res.json();
}

export async function getDocument(id: number): Promise<DocumentSummary> {
  const res = await fetch(`${API_BASE}/documents/${id}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Document ${id} not found`);
  return res.json();
}

// The raw PDF, for react-pdf to render.
export function documentFileUrl(id: number): string {
  return `${API_BASE}/documents/${id}/file`;
}

export async function askQuestion(
  id: number,
  question: string,
): Promise<ChatAnswer> {
  const res = await fetch(`${API_BASE}/documents/${id}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
  if (!res.ok) throw new Error(`Chat failed (${res.status})`);
  return res.json();
}
