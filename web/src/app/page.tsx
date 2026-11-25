"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Nav } from "@/components/nav";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { deleteDocument, listDocuments, type DocumentSummary } from "@/lib/api";

function sourceLabel(source: string): string {
  try {
    return new URL(source).hostname.replace(/^www\./, "");
  } catch {
    return source;
  }
}

export default function Library() {
  const [docs, setDocs] = useState<DocumentSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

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

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-3xl flex-col gap-8 px-4 py-12">
      <header className="flex flex-col gap-3">
        <Nav />
        <div className="flex items-center gap-3">
          <h1 className="text-3xl font-semibold tracking-tight">
            AI Research Radar
          </h1>
          <Badge variant="secondary">Library</Badge>
        </div>
        <p className="text-muted-foreground">
          Your documents. Open one to read it with a chat beside it that answers
          only from that document and cites the page.
        </p>
      </header>

      {error && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Can&apos;t reach the API</CardTitle>
            <CardDescription>
              {error}. Is the backend running on{" "}
              <code className="bg-muted rounded px-1">:8000</code>? Start it with{" "}
              <code className="bg-muted rounded px-1">
                uv run uvicorn radar.main:app --reload
              </code>{" "}
              in <code className="bg-muted rounded px-1">api/</code>.
            </CardDescription>
          </CardHeader>
        </Card>
      )}

      {!error && docs === null && (
        <p className="text-muted-foreground text-sm">Loading your library…</p>
      )}

      {docs?.length === 0 && (
        <p className="text-muted-foreground text-sm">
          No documents yet. Ingest one with{" "}
          <code className="bg-muted rounded px-1">radar ingest path/to.pdf</code>.
        </p>
      )}

      <section className="flex flex-col gap-3">
        {docs?.map((doc) => (
          <Card key={doc.id} className="transition-colors hover:border-foreground/30">
            <CardHeader className="flex flex-row items-start justify-between gap-3">
              <Link href={`/reader/${doc.id}`} className="group flex-1">
                <CardTitle className="text-base group-hover:underline">
                  {doc.title ?? doc.source}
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
          </Card>
        ))}
      </section>
    </main>
  );
}
