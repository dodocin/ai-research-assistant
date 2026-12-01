"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Nav } from "@/components/nav";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  draftReflection,
  getMovesSummary,
  listDocuments,
  listInsights,
  starReflection,
  type MovesSummary,
  type Reflection,
} from "@/lib/api";
import { readGamification } from "@/lib/gamification";

export default function Insights() {
  const [items, setItems] = useState<Reflection[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [drafts, setDrafts] = useState<Record<number, string>>({});
  const [drafting, setDrafting] = useState<number | null>(null);
  const [moves, setMoves] = useState<MovesSummary | null>(null);
  const [game, setGame] = useState(false);
  const [deepReads, setDeepReads] = useState(0);

  function refresh() {
    listInsights()
      .then(setItems)
      .catch((e) => setError(String(e)));
    getMovesSummary()
      .then(setMoves)
      .catch(() => setMoves(null));
    listDocuments()
      .then((docs) => setDeepReads(docs.filter((d) => d.deep_read).length))
      .catch(() => setDeepReads(0));
  }
  useEffect(refresh, []);
  useEffect(() => setGame(readGamification()), []);

  async function star(id: number) {
    try {
      const updated = await starReflection(id);
      setItems((xs) => xs?.map((i) => (i.id === id ? updated : i)) ?? null);
    } catch (e) {
      setError(String(e));
    }
  }
  async function draft(id: number) {
    setDrafting(id);
    try {
      const text = await draftReflection(id);
      setDrafts((d) => ({ ...d, [id]: text }));
    } catch (e) {
      setError(String(e));
    } finally {
      setDrafting(null);
    }
  }

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-3xl flex-col gap-6 px-4 py-10">
      <header className="flex flex-col gap-3">
        <Nav />
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Insights</h1>
          <p className="text-muted-foreground text-sm">
            Your reflections, newest first. Star the ones worth keeping, and turn
            a starred one into a short draft (your words, lightly cleaned up).
          </p>
        </div>
        {error && <p className="text-sm text-red-600">{error}</p>}
      </header>

      {/* Gamification stats — only when the toggle is on (Settings) */}
      {game && (
        <div className="flex gap-3">
          {[
            ["Deep reads", deepReads],
            ["Thinking moves", moves?.total ?? 0],
            ["Points", (moves?.total ?? 0) + deepReads * 5],
          ].map(([label, n]) => (
            <div key={label} className="bg-muted/40 flex-1 rounded-md p-3 text-center">
              <div className="text-2xl font-semibold">{n}</div>
              <div className="text-muted-foreground text-xs">{label}</div>
            </div>
          ))}
        </div>
      )}

      {/* Thinking moves — a shape, not a score */}
      {moves && moves.total > 0 && (
        <section className="flex flex-col gap-2">
          <h2 className="text-sm font-medium">Thinking moves you&apos;ve made</h2>
          <div className="flex flex-col gap-1">
            {Object.entries(moves.counts).map(([label, n]) => {
              const max = Math.max(1, ...Object.values(moves.counts));
              return (
                <div key={label} className="flex items-center gap-2 text-xs">
                  <span className="text-muted-foreground w-44 shrink-0 text-right">
                    {label}
                  </span>
                  <div className="bg-muted h-3 flex-1 overflow-hidden rounded">
                    <div
                      className="bg-primary/60 h-full"
                      style={{ width: `${(n / max) * 100}%` }}
                    />
                  </div>
                  <span className="text-muted-foreground w-5">{n}</span>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {items === null && !error && (
        <p className="text-muted-foreground text-sm">Loading…</p>
      )}
      {items?.length === 0 && (
        <p className="text-muted-foreground text-sm">
          No reflections yet. Open a document and answer “What changes for me?”.
        </p>
      )}

      <section className="flex flex-col gap-3">
        {items?.map((it) => (
          <Card key={it.id}>
            <CardHeader className="flex flex-row items-start justify-between gap-3">
              <Link
                href={`/reader/${it.document_id}`}
                className="text-sm font-medium hover:underline"
              >
                {it.document_title ?? `Document #${it.document_id}`}
              </Link>
              <button
                onClick={() => star(it.id)}
                title={it.starred ? "Unstar" : "Star"}
                className={it.starred ? "text-yellow-500" : "text-muted-foreground"}
              >
                {it.starred ? "★" : "☆"}
              </button>
            </CardHeader>
            <CardContent className="flex flex-col gap-2 pt-0">
              <p className="text-sm whitespace-pre-wrap">{it.text}</p>
              {it.starred && (
                <div>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => draft(it.id)}
                    disabled={drafting === it.id}
                  >
                    {drafting === it.id ? "Drafting…" : "Make a draft"}
                  </Button>
                </div>
              )}
              {drafts[it.id] && (
                <textarea
                  defaultValue={drafts[it.id]}
                  rows={5}
                  className="border-input bg-muted/30 rounded-md border px-3 py-2 text-sm"
                />
              )}
            </CardContent>
          </Card>
        ))}
      </section>
    </main>
  );
}
