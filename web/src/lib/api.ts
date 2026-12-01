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
  summary: string | null;
  tags: string[] | null;
  deep_read: boolean;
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

export type DocumentPage = { page_number: number; text: string };
export type DocumentDetail = DocumentSummary & { pages: DocumentPage[] };

export async function getDocument(id: number): Promise<DocumentDetail> {
  const res = await fetch(`${API_BASE}/documents/${id}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Document ${id} not found`);
  return res.json();
}

// The raw PDF, for react-pdf to render.
export function documentFileUrl(id: number): string {
  return `${API_BASE}/documents/${id}/file`;
}

export function documentExportUrl(id: number): string {
  return `${API_BASE}/documents/${id}/export`;
}

export async function deleteDocument(id: number): Promise<void> {
  const res = await fetch(`${API_BASE}/documents/${id}`, { method: "DELETE" });
  if (!res.ok) throw new Error(`Remove failed (${res.status})`);
}

export async function addDocumentByUrl(url: string): Promise<DocumentSummary> {
  const res = await fetch(`${API_BASE}/documents/by-url`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });
  if (!res.ok) {
    const detail = await res
      .json()
      .then((d) => d.detail)
      .catch(() => null);
    throw new Error(detail || `Add failed (${res.status})`);
  }
  return res.json();
}

export type ReaderSummary = {
  persona: string;
  summary: string;
  citations: Citation[] | null;
  created_at: string;
};

export type Persona = {
  id: number;
  key: string;
  label: string;
  focus: string;
  position: number;
};

export async function listPersonas(): Promise<Persona[]> {
  const res = await fetch(`${API_BASE}/personas`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Load personas failed (${res.status})`);
  return res.json();
}

export async function createPersona(body: {
  key: string;
  label: string;
  focus: string;
}): Promise<Persona> {
  const res = await fetch(`${API_BASE}/personas`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`Create persona failed (${res.status})`);
  return res.json();
}

export async function updatePersona(
  id: number,
  body: { label?: string; focus?: string },
): Promise<Persona> {
  const res = await fetch(`${API_BASE}/personas/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`Update persona failed (${res.status})`);
  return res.json();
}

export async function deletePersona(id: number): Promise<void> {
  const res = await fetch(`${API_BASE}/personas/${id}`, { method: "DELETE" });
  if (!res.ok) throw new Error(`Delete persona failed (${res.status})`);
}

export async function getSummary(
  id: number,
  persona: string,
): Promise<ReaderSummary> {
  const res = await fetch(
    `${API_BASE}/documents/${id}/summary?persona=${persona}`,
    { cache: "no-store" },
  );
  if (!res.ok) throw new Error(`Summary failed (${res.status})`);
  return res.json();
}

// --- Think modes (M6) -----------------------------------------------------

export type QuizQuestion = {
  prompt: string;
  options: string[];
  difficulty: string;
};

export type ThinkExchange = {
  id: number;
  document_id: number;
  mode: string;
  questions?: QuizQuestion[] | null;
  prompt?: string | null;
};

export type ThinkMove = { move: string; quote: string };

export type ThinkStep = {
  reply: string;
  pages: number[];
  moves: ThinkMove[];
  suggestion: string | null;
  done: boolean;
  strongest: string | null;
  weakest: string | null;
  round: number;
};

export async function respondThink(
  exchangeId: number,
  text: string,
  stance?: string,
): Promise<ThinkStep> {
  const res = await fetch(`${API_BASE}/think/${exchangeId}/respond`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, stance: stance ?? null }),
  });
  if (!res.ok) throw new Error(`Respond failed (${res.status})`);
  return res.json();
}

export type MovesSummary = { counts: Record<string, number>; total: number };

export async function getMovesSummary(): Promise<MovesSummary> {
  const res = await fetch(`${API_BASE}/thinking-moves`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Load moves failed (${res.status})`);
  return res.json();
}

export type ThinkSetup = { quiz: string; what_if: string; push_back: string };

export async function getThinkSetup(): Promise<ThinkSetup> {
  const res = await fetch(`${API_BASE}/think-setup`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Load Think setup failed (${res.status})`);
  return res.json();
}

export async function putThinkSetup(body: ThinkSetup): Promise<ThinkSetup> {
  const res = await fetch(`${API_BASE}/think-setup`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`Save Think setup failed (${res.status})`);
  return res.json();
}

export type QuizResult = {
  prompt: string;
  chosen_index: number;
  correct_index: number;
  is_correct: boolean;
  explanation: string;
  page: number | null;
  difficulty: string;
};

export type QuizGrade = {
  score: number;
  total: number;
  results: QuizResult[];
};

export async function startThink(
  id: number,
  mode: string,
): Promise<ThinkExchange> {
  const res = await fetch(`${API_BASE}/documents/${id}/think`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ mode }),
  });
  if (!res.ok) throw new Error(`Start ${mode} failed (${res.status})`);
  return res.json();
}

export async function gradeQuiz(
  exchangeId: number,
  answers: number[],
  confidences: (string | null)[],
): Promise<QuizGrade> {
  const res = await fetch(`${API_BASE}/think/${exchangeId}/grade`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ answers, confidences }),
  });
  if (!res.ok) throw new Error(`Grade failed (${res.status})`);
  return res.json();
}

export type Reflection = {
  id: number;
  document_id: number;
  document_title: string | null;
  text: string;
  starred: boolean;
  updated_at: string;
};

export async function getReflection(id: number): Promise<Reflection | null> {
  const res = await fetch(`${API_BASE}/documents/${id}/reflection`, {
    cache: "no-store",
  });
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`Load reflection failed (${res.status})`);
  return res.json();
}

export async function putReflection(
  id: number,
  text: string,
): Promise<Reflection | null> {
  const res = await fetch(`${API_BASE}/documents/${id}/reflection`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });
  if (res.status === 404) return null; // empty text clears it
  if (!res.ok) throw new Error(`Save reflection failed (${res.status})`);
  return res.json();
}

export async function listInsights(): Promise<Reflection[]> {
  const res = await fetch(`${API_BASE}/insights`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Load insights failed (${res.status})`);
  return res.json();
}

export async function starReflection(id: number): Promise<Reflection> {
  const res = await fetch(`${API_BASE}/reflections/${id}/star`, { method: "POST" });
  if (!res.ok) throw new Error(`Star failed (${res.status})`);
  return res.json();
}

export async function draftReflection(id: number): Promise<string> {
  const res = await fetch(`${API_BASE}/reflections/${id}/draft`, { method: "POST" });
  if (!res.ok) throw new Error(`Draft failed (${res.status})`);
  return (await res.json()).draft;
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

// --- Sources & inbox (M5) -------------------------------------------------

export type Source = {
  id: number;
  name: string;
  kind: string;
  config: string;
  enabled: boolean;
  include_keywords: string | null;
  exclude_keywords: string | null;
  last_polled_at: string | null;
  created_at: string;
};

export type InboxItem = {
  id: number;
  source_id: number | null;
  kind: string;
  external_url: string;
  title: string | null;
  published_date: string | null;
  summary: string | null;
  status: string;
  document_id: number | null;
  discovered_at: string;
};

async function json<T>(res: Response, what: string): Promise<T> {
  if (!res.ok) throw new Error(`${what} failed (${res.status})`);
  return res.json();
}

export async function listSources(): Promise<Source[]> {
  return json(await fetch(`${API_BASE}/sources`, { cache: "no-store" }), "Load sources");
}

export async function createSource(body: {
  kind: string;
  config: string;
  name?: string;
  include_keywords?: string;
  exclude_keywords?: string;
}): Promise<Source> {
  const res = await fetch(`${API_BASE}/sources`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return json(res, "Create source");
}

export async function toggleSource(id: number): Promise<Source> {
  return json(await fetch(`${API_BASE}/sources/${id}/toggle`, { method: "POST" }), "Toggle");
}

export async function deleteSource(id: number): Promise<void> {
  const res = await fetch(`${API_BASE}/sources/${id}`, { method: "DELETE" });
  if (!res.ok) throw new Error(`Delete source failed (${res.status})`);
}

export async function pollSources(): Promise<{
  sources_polled: number;
  new_items: number;
  errors: string[];
}> {
  return json(await fetch(`${API_BASE}/poll`, { method: "POST" }), "Poll");
}

export async function listInbox(): Promise<InboxItem[]> {
  return json(await fetch(`${API_BASE}/inbox`, { cache: "no-store" }), "Load inbox");
}

export async function admitItem(id: number): Promise<DocumentSummary> {
  return json(await fetch(`${API_BASE}/inbox/${id}/admit`, { method: "POST" }), "Admit");
}

export async function skipItem(id: number): Promise<InboxItem> {
  return json(await fetch(`${API_BASE}/inbox/${id}/skip`, { method: "POST" }), "Skip");
}
