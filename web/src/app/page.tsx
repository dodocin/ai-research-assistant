"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { listDocuments, type DocumentSummary } from "@/lib/api";

export default function Library() {
  const [docs, setDocs] = useState<DocumentSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listDocuments()
      .then(setDocs)
      .catch((e) => setError(String(e)));
  }, []);

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-3xl flex-col gap-8 px-4 py-12">
      <header className="flex flex-col gap-3">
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
          <Link key={doc.id} href={`/reader/${doc.id}`} className="group">
            <Card className="transition-colors group-hover:border-foreground/30">
              <CardHeader>
                <CardTitle className="text-base">
                  {doc.title ?? doc.source}
                </CardTitle>
                <CardDescription className="flex flex-wrap items-center gap-x-3 gap-y-1">
                  <span>{doc.page_count} pages</span>
                  {doc.authors && <span>· {doc.authors}</span>}
                  {doc.published_date && <span>· {doc.published_date}</span>}
                </CardDescription>
              </CardHeader>
            </Card>
          </Link>
        ))}
      </section>
    </main>
  );
}
