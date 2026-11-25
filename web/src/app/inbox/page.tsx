"use client";

import { useEffect, useState } from "react";

import { Nav } from "@/components/nav";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  admitItem,
  listInbox,
  pollSources,
  skipItem,
  type InboxItem,
} from "@/lib/api";

export default function Inbox() {
  const [items, setItems] = useState<InboxItem[] | null>(null);
  const [busy, setBusy] = useState<number | null>(null);
  const [polling, setPolling] = useState(false);
  const [note, setNote] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  function refresh() {
    listInbox()
      .then(setItems)
      .catch((e) => setError(String(e)));
  }

  useEffect(refresh, []);

  async function onPoll() {
    setPolling(true);
    setNote(null);
    setError(null);
    try {
      const r = await pollSources();
      setNote(`Checked ${r.sources_polled} source(s) — ${r.new_items} new item(s).`);
      setError(r.errors.length ? r.errors.join(" · ") : null);
      refresh();
    } catch (e) {
      setError(String(e));
    } finally {
      setPolling(false);
    }
  }

  async function act(id: number, fn: (id: number) => Promise<unknown>) {
    setBusy(id);
    setError(null);
    try {
      await fn(id);
      setItems((xs) => xs?.filter((i) => i.id !== id) ?? null);
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(null);
    }
  }

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-3xl flex-col gap-6 px-4 py-10">
      <header className="flex flex-col gap-3">
        <Nav />
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">Review inbox</h1>
            <p className="text-muted-foreground text-sm">
              Candidates from your sources. Nothing enters your library until you
              admit it.
            </p>
          </div>
          <Button onClick={onPoll} disabled={polling}>
            {polling ? "Checking…" : "Check sources"}
          </Button>
        </div>
        {note && <p className="text-muted-foreground text-sm">{note}</p>}
        {error && <p className="text-sm text-red-600">{error}</p>}
      </header>

      {items === null && !error && (
        <p className="text-muted-foreground text-sm">Loading…</p>
      )}
      {items?.length === 0 && (
        <p className="text-muted-foreground text-sm">
          Inbox empty. Add sources on the Sources page, then Check sources.
        </p>
      )}

      <section className="flex flex-col gap-3">
        {items?.map((item) => (
          <Card key={item.id}>
            <CardHeader>
              <CardTitle className="text-base leading-snug">
                {item.title ?? item.external_url}
              </CardTitle>
              <CardDescription className="flex flex-wrap items-center gap-x-2">
                <span className="uppercase">{item.kind}</span>
                {item.published_date && <span>· {item.published_date}</span>}
                <span>
                  ·{" "}
                  <a
                    href={item.external_url}
                    target="_blank"
                    rel="noreferrer"
                    className="underline"
                  >
                    original
                  </a>
                </span>
              </CardDescription>
            </CardHeader>
            {item.summary && (
              <CardContent className="text-muted-foreground -mt-2 line-clamp-3 text-sm">
                {item.summary}
              </CardContent>
            )}
            <CardContent className="flex gap-2 pt-0">
              <Button
                size="sm"
                onClick={() => act(item.id, admitItem)}
                disabled={busy === item.id}
              >
                {busy === item.id ? "Admitting…" : "Admit"}
              </Button>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => act(item.id, skipItem)}
                disabled={busy === item.id}
              >
                Skip
              </Button>
            </CardContent>
          </Card>
        ))}
      </section>
    </main>
  );
}
