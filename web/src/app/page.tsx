"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { Nav } from "@/components/nav";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  addDocumentByUrl,
  deleteDocument,
  listDocuments,
  type DocumentSummary,
} from "@/lib/api";

function sourceLabel(source: string): string {
  try {
    return new URL(source).hostname.replace(/^www\./, "");
  } catch {
    return source;
  }
}

function docDate(doc: DocumentSummary): number {
  return new Date(doc.published_date ?? doc.created_at).getTime();
}

const DATE_WINDOWS: Record<string, number> = {
  "7": 7,
  "30": 30,
  "365": 365,
};

export default function Library() {
  const [docs, setDocs] = useState<DocumentSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [source, setSource] = useState("all");
  const [tag, setTag] = useState<string | null>(null);
  const [since, setSince] = useState("all");
  const [cutoff, setCutoff] = useState<number | null>(null);
  const [showTags, setShowTags] = useState(false);
  const [addUrl, setAddUrl] = useState("");
  const [adding, setAdding] = useState(false);

  async function add() {
    const url = addUrl.trim();
    if (!url || adding) return;
    setAdding(true);
    setError(null);
    try {
      const doc = await addDocumentByUrl(url);
      setAddUrl("");
      setDocs((xs) => [doc, ...(xs ?? []).filter((d) => d.id !== doc.id)]);
    } catch (e) {
      setError(String(e));
    } finally {
      setAdding(false);
    }
  }

  function pickWindow(value: string) {
    setSince(value);
    // Date.now() in an event handler (not during render) keeps the memo pure.
    setCutoff(value in DATE_WINDOWS ? Date.now() - DATE_WINDOWS[value] * 86_400_000 : null);
  }

  useEffect(() => {
    listDocuments()
      .then(setDocs)
      .catch((e) => setError(String(e)));
  }, []);

  async function remove(id: number, title: string) {
    if (!confirm(`Remove "${title}" from your library?`)) return;
    try {
      await deleteDocument(id);
      setDocs((xs) => xs?.filter((d) => d.id !== id) ?? null);
    } catch (e) {
      setError(String(e));
    }
  }

  const sources = useMemo(
    () => [...new Set((docs ?? []).map((d) => sourceLabel(d.source)))].sort(),
    [docs],
  );
  const tags = useMemo(
    () => [...new Set((docs ?? []).flatMap((d) => d.tags ?? []))].sort(),
    [docs],
  );

  const filtered = useMemo(() => {
    if (!docs) return null;
    return docs.filter(
      (d) =>
        (source === "all" || sourceLabel(d.source) === source) &&
        (!tag || (d.tags ?? []).includes(tag)) &&
        (cutoff === null || docDate(d) >= cutoff),
    );
  }, [docs, source, tag, cutoff]);

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-3xl flex-col gap-6 px-4 py-12">
      <header className="flex flex-col gap-3">
        <Nav />
        <div className="flex items-center gap-3">
          <h1 className="text-3xl font-semibold tracking-tight">
            AI Research Radar
          </h1>
          <Badge variant="secondary">Library</Badge>
        </div>
      </header>

      {error && <p className="text-sm text-red-600">{error}</p>}

      {/* Add a paper by link */}
      <div className="flex gap-2">
        <input
          value={addUrl}
          onChange={(e) => setAddUrl(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && add()}
          placeholder="Add a paper: paste an arXiv, PDF, or article link…"
          className="border-input focus-visible:ring-ring flex-1 rounded-md border bg-transparent px-3 py-2 text-sm outline-none focus-visible:ring-2"
        />
        <Button onClick={add} disabled={adding || !addUrl.trim()}>
          {adding ? "Adding…" : "Add"}
        </Button>
      </div>

      {/* Filters */}
      {docs && docs.length > 0 && (
        <div className="flex flex-col gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={source}
              onChange={(e) => setSource(e.target.value)}
              className="border-input rounded-md border bg-transparent px-2 py-1.5 text-sm"
            >
              <option value="all">All sources</option>
              {sources.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
            <select
              value={since}
              onChange={(e) => pickWindow(e.target.value)}
              className="border-input rounded-md border bg-transparent px-2 py-1.5 text-sm"
            >
              <option value="all">Any time</option>
              <option value="7">Past week</option>
              <option value="30">Past month</option>
              <option value="365">Past year</option>
            </select>
            {tags.length > 0 && (
              <button
                onClick={() => setShowTags((v) => !v)}
                className="border-input text-muted-foreground hover:text-foreground rounded-md border px-2.5 py-1.5 text-sm"
              >
                {showTags ? "Hide topics" : "Topics"}
              </button>
            )}
            {tag && (
              <button
                onClick={() => setTag(null)}
                className="bg-primary text-primary-foreground rounded-full px-2.5 py-0.5 text-xs"
              >
                {tag} ✕
              </button>
            )}
          </div>
          {showTags && tags.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {tags.map((t) => (
                <button
                  key={t}
                  onClick={() => setTag(tag === t ? null : t)}
                  className={
                    tag === t
                      ? "bg-primary text-primary-foreground rounded-full px-2.5 py-0.5 text-xs"
                      : "bg-muted text-muted-foreground hover:bg-muted/70 rounded-full px-2.5 py-0.5 text-xs"
                  }
                >
                  {t}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {!error && docs === null && (
        <p className="text-muted-foreground text-sm">Loading your library…</p>
      )}
      {docs?.length === 0 && (
        <p className="text-muted-foreground text-sm">
          No documents yet. Add sources on the Sources page, or ingest a PDF.
        </p>
      )}
      {filtered?.length === 0 && docs && docs.length > 0 && (
        <p className="text-muted-foreground text-sm">Nothing matches these filters.</p>
      )}

      <section className="flex flex-col gap-3">
        {filtered?.map((doc) => (
          <Card key={doc.id} className="transition-colors hover:border-foreground/30">
            <CardHeader className="flex flex-row items-start justify-between gap-3">
              <Link href={`/reader/${doc.id}`} className="group flex-1">
                <CardTitle className="flex items-center gap-2 text-base group-hover:underline">
                  {doc.title ?? doc.source}
                  {doc.deep_read && (
                    <span
                      title="Deep read — you've thought and reflected on this"
                      className="bg-primary/10 text-primary rounded-full px-2 py-0.5 text-[10px] font-normal"
                    >
                      deep read
                    </span>
                  )}
                </CardTitle>
                <CardDescription className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1">
                  <span className="text-foreground/70">{sourceLabel(doc.source)}</span>
                  <span>· {doc.source_type}</span>
                  <span>· {doc.page_count} pages</span>
                  {doc.published_date && <span>· {doc.published_date}</span>}
                </CardDescription>
              </Link>
              <button
                onClick={() => remove(doc.id, doc.title ?? doc.source)}
                className="text-muted-foreground shrink-0 text-xs hover:text-red-600"
              >
                Remove
              </button>
            </CardHeader>
            {(doc.summary || (doc.tags?.length ?? 0) > 0) && (
              <CardContent className="flex flex-col gap-2 pt-0">
                {doc.summary && (
                  <p className="text-muted-foreground text-sm">{doc.summary}</p>
                )}
                {doc.tags && doc.tags.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {doc.tags.map((t) => (
                      <button
                        key={t}
                        onClick={() => setTag(t)}
                        className="bg-muted text-muted-foreground hover:bg-muted/70 rounded-full px-2 py-0.5 text-xs"
                      >
                        {t}
                      </button>
                    ))}
                  </div>
                )}
              </CardContent>
            )}
          </Card>
        ))}
      </section>
    </main>
  );
}
