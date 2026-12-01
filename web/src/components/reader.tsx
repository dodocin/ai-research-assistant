"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Document, Page, pdfjs } from "react-pdf";
import "react-pdf/dist/Page/TextLayer.css";
import "react-pdf/dist/Page/AnnotationLayer.css";

import { Button } from "@/components/ui/button";
import { TextReader } from "@/components/text-reader";
import { ThinkPanel } from "@/components/think-panel";
import {
  askQuestion,
  documentExportUrl,
  documentFileUrl,
  getDocument,
  getReflection,
  getSummary,
  listPersonas,
  putReflection,
  type ChatAnswer,
  type DocumentDetail,
  type Persona,
  type ReaderSummary,
} from "@/lib/api";

// The worker was copied to public/ so its version matches pdfjs-dist exactly.
pdfjs.GlobalWorkerOptions.workerSrc = "/pdf.worker.min.mjs";

type Turn = { question: string; answer?: ChatAnswer; error?: string };
type Highlight = { page: number; span: string };

const norm = (s: string) => s.replace(/\s+/g, " ").trim().toLowerCase();

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

export function Reader({ documentId }: { documentId: number }) {
  const [meta, setMeta] = useState<DocumentDetail | null>(null);
  const [numPages, setNumPages] = useState(0);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [highlight, setHighlight] = useState<Highlight | null>(null);
  const [pageWidth, setPageWidth] = useState(640);
  // react-pdf needs browser APIs (canvas/DOM), so render it only after mount.
  const [mounted, setMounted] = useState(false);
  const [summary, setSummary] = useState<ReaderSummary | null>(null);
  const [summaryPersona, setSummaryPersona] = useState<string | null>(null);
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [personas, setPersonas] = useState<Persona[]>([]);
  const [reflection, setReflection] = useState("");
  const [reflectionSaved, setReflectionSaved] = useState(false);
  const [showReflection, setShowReflection] = useState(false);
  const [tab, setTab] = useState<"chat" | "think">("chat");

  const pdfPaneRef = useRef<HTMLDivElement>(null);
  const fileUrl = useMemo(() => documentFileUrl(documentId), [documentId]);

  useEffect(() => setMounted(true), []);

  useEffect(() => {
    listPersonas()
      .then(setPersonas)
      .catch(() => setPersonas([]));
  }, []);

  useEffect(() => {
    getReflection(documentId)
      .then((r) => {
        if (r) {
          setReflection(r.text);
          setShowReflection(true);
        }
      })
      .catch(() => {});
  }, [documentId]);

  async function saveReflection() {
    try {
      await putReflection(documentId, reflection);
      setReflectionSaved(true);
      setTimeout(() => setReflectionSaved(false), 1500);
    } catch {
      /* ignore */
    }
  }

  useEffect(() => {
    getDocument(documentId)
      .then(setMeta)
      .catch(() => setMeta(null));
  }, [documentId]);

  // Size the PDF to the left pane.
  useEffect(() => {
    const el = pdfPaneRef.current;
    if (!el) return;
    const measure = () => setPageWidth(Math.max(320, el.clientWidth - 48));
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // When a citation is clicked, scroll its page into view.
  useEffect(() => {
    if (!highlight) return;
    document
      .getElementById(`radar-page-${highlight.page}`)
      ?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [highlight]);

  async function loadSummary(persona: string) {
    if (summaryPersona === persona) {
      setSummaryPersona(null);
      setSummary(null);
      return;
    }
    setSummaryPersona(persona);
    setSummary(null);
    setSummaryLoading(true);
    try {
      setSummary(await getSummary(documentId, persona));
    } catch {
      setSummaryPersona(null);
    } finally {
      setSummaryLoading(false);
    }
  }

  async function send() {
    const q = question.trim();
    if (!q || loading) return;
    setQuestion("");
    setTurns((t) => [...t, { question: q }]);
    setLoading(true);
    try {
      const answer = await askQuestion(documentId, q);
      setTurns((t) =>
        t.map((turn, i) => (i === t.length - 1 ? { ...turn, answer } : turn)),
      );
    } catch (e) {
      setTurns((t) =>
        t.map((turn, i) =>
          i === t.length - 1 ? { ...turn, error: String(e) } : turn,
        ),
      );
    } finally {
      setLoading(false);
    }
  }

  // Highlight the cited span's words on the active page's text layer.
  const textRenderer = useCallback(
    (item: { str: string }) => {
      if (!highlight) return escapeHtml(item.str);
      const piece = norm(item.str);
      if (piece.length > 1 && norm(highlight.span).includes(piece)) {
        return `<mark class="radar-hl">${escapeHtml(item.str)}</mark>`;
      }
      return escapeHtml(item.str);
    },
    [highlight],
  );

  return (
    <div className="flex h-screen flex-col">
      <header className="flex items-center gap-3 border-b px-4 py-2.5">
        <Link
          href="/"
          className="text-muted-foreground hover:text-foreground text-sm"
        >
          ← Library
        </Link>
        <h1 className="truncate text-sm font-medium">
          {meta?.title ?? `Document #${documentId}`}
        </h1>
        <a
          href={documentExportUrl(documentId)}
          className="text-muted-foreground hover:text-foreground ml-auto text-xs whitespace-nowrap"
          title="Export as Markdown for Obsidian"
        >
          Export ↓
        </a>
        {meta?.source?.startsWith("http") && (
          <a
            href={meta.source}
            target="_blank"
            rel="noreferrer"
            className="text-muted-foreground hover:text-foreground text-xs whitespace-nowrap"
          >
            Open original ↗
          </a>
        )}
        {meta && (
          <span
            className={`text-muted-foreground text-xs ${meta.source?.startsWith("http") ? "" : "ml-auto"}`}
          >
            {meta.source_type === "url" ? "web article" : `${meta.page_count} pages`}
          </span>
        )}
      </header>

      <div className="flex min-h-0 flex-1">
        {/* Left: the document — PDF viewer, or text view for web articles */}
        <div ref={pdfPaneRef} className="bg-muted/30 min-h-0 flex-1 overflow-y-auto p-6">
          {!mounted || !meta ? (
            <p className="text-muted-foreground text-sm">Loading…</p>
          ) : meta.source_type === "pdf" ? (
            <Document
              file={fileUrl}
              onLoadSuccess={({ numPages }) => setNumPages(numPages)}
              loading={<p className="text-muted-foreground text-sm">Loading PDF…</p>}
              error={
                <p className="text-sm text-red-600">
                  Couldn&apos;t load the PDF. Is the API running on :8000?
                </p>
              }
            >
              {Array.from({ length: numPages }, (_, i) => i + 1).map((n) => (
                <div
                  key={n}
                  id={`radar-page-${n}`}
                  className="mx-auto mb-4 w-fit bg-white shadow-sm"
                >
                  <Page
                    pageNumber={n}
                    width={pageWidth}
                    customTextRenderer={highlight?.page === n ? textRenderer : undefined}
                  />
                </div>
              ))}
            </Document>
          ) : (
            <TextReader
              text={meta.pages.map((p) => p.text).join("\n\n")}
              highlightSpan={highlight?.span ?? null}
            />
          )}
        </div>

        {/* Right: the chat */}
        <div className="flex w-[380px] min-w-[320px] flex-col border-l">
          {/* Reader-specific summaries */}
          <div className="flex flex-col gap-2 border-b p-3">
            <div className="flex items-center gap-1.5">
              <span className="text-muted-foreground text-xs">Summary for:</span>
              {personas.map((p) => (
                <button
                  key={p.key}
                  onClick={() => loadSummary(p.key)}
                  title={p.focus}
                  className={
                    summaryPersona === p.key
                      ? "bg-primary text-primary-foreground rounded px-2 py-0.5 text-xs"
                      : "bg-muted text-muted-foreground hover:bg-muted/70 rounded px-2 py-0.5 text-xs"
                  }
                >
                  {p.label}
                </button>
              ))}
            </div>
            {summaryLoading && (
              <p className="text-muted-foreground text-xs">Summarizing…</p>
            )}
            {summary && (
              <div className="bg-muted/40 max-h-[38vh] overflow-y-auto rounded-md p-2.5 text-sm">
                <p className="whitespace-pre-wrap">{summary.summary}</p>
                {summary.citations && summary.citations.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {summary.citations.map((c, j) => (
                      <button
                        key={j}
                        onClick={() =>
                          setHighlight({ page: c.page_number, span: c.quoted_text })
                        }
                        title={c.quoted_text}
                        className="bg-primary/10 text-primary hover:bg-primary/20 rounded px-1.5 py-0.5 text-xs"
                      >
                        p.{c.page_number}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Chat | Think tabs */}
          <div className="flex gap-1 border-b px-3 py-1.5 text-sm">
            {(["chat", "think"] as const).map((t) => (
              <button
                key={t}
                onClick={() => setTab(t)}
                className={
                  tab === t
                    ? "bg-muted rounded px-2.5 py-1 font-medium capitalize"
                    : "text-muted-foreground hover:text-foreground rounded px-2.5 py-1 capitalize"
                }
              >
                {t}
              </button>
            ))}
          </div>

          {tab === "think" && (
            <ThinkPanel
              documentId={documentId}
              onCite={(page) => setHighlight({ page, span: "" })}
            />
          )}

          {tab === "chat" && (
            <>
          <div className="flex-1 space-y-4 overflow-y-auto p-4">
            {turns.length === 0 && (
              <p className="text-muted-foreground text-sm">
                Ask a question about this document. Answers come only from the
                text, with citations you can click to jump to the page.
              </p>
            )}
            {turns.map((turn, i) => (
              <div key={i} className="space-y-2">
                <p className="bg-muted rounded-lg px-3 py-2 text-sm font-medium">
                  {turn.question}
                </p>
                {turn.error && (
                  <p className="text-sm text-red-600">{turn.error}</p>
                )}
                {turn.answer && (
                  <div className="space-y-2">
                    <p
                      className={
                        turn.answer.declined
                          ? "text-muted-foreground text-sm italic"
                          : "text-sm whitespace-pre-wrap"
                      }
                    >
                      {turn.answer.answer}
                    </p>
                    {turn.answer.citations.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {turn.answer.citations.map((c, j) => (
                          <button
                            key={j}
                            onClick={() =>
                              setHighlight({
                                page: c.page_number,
                                span: c.quoted_text,
                              })
                            }
                            title={c.quoted_text}
                            className="bg-primary/10 text-primary hover:bg-primary/20 rounded px-1.5 py-0.5 text-xs"
                          >
                            p.{c.page_number}
                          </button>
                        ))}
                      </div>
                    )}
                    <p className="text-muted-foreground text-[11px]">
                      {turn.answer.model} ·{" "}
                      {turn.answer.input_tokens + turn.answer.output_tokens} tok ·
                      ${turn.answer.cost_usd.toFixed(4)} · {turn.answer.latency_ms}
                      ms
                    </p>
                  </div>
                )}
              </div>
            ))}
            {loading && (
              <p className="text-muted-foreground text-sm">Thinking…</p>
            )}
          </div>

          <div className="flex gap-2 border-t p-3">
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && send()}
              placeholder="Ask this document…"
              className="border-input focus-visible:ring-ring flex-1 rounded-md border bg-transparent px-3 py-2 text-sm outline-none focus-visible:ring-2"
            />
            <Button onClick={send} disabled={loading || !question.trim()}>
              Ask
            </Button>
          </div>
            </>
          )}

          {/* Optional reflection — "What changes for me?" */}
          <div className="border-t p-3">
            {!showReflection ? (
              <button
                onClick={() => setShowReflection(true)}
                className="text-muted-foreground hover:text-foreground text-xs"
              >
                + What changes for me?
              </button>
            ) : (
              <div className="flex flex-col gap-2">
                <span className="text-muted-foreground text-xs">
                  What changes for me?
                </span>
                <textarea
                  value={reflection}
                  onChange={(e) => setReflection(e.target.value)}
                  rows={2}
                  placeholder="Your take — saved with this document…"
                  className="border-input focus-visible:ring-ring rounded-md border bg-transparent px-3 py-2 text-sm outline-none focus-visible:ring-2"
                />
                <div>
                  <Button size="sm" variant="secondary" onClick={saveReflection}>
                    {reflectionSaved ? "Saved ✓" : "Save note"}
                  </Button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
