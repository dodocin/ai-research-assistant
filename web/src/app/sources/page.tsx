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
  createSource,
  deleteSource,
  listSources,
  toggleSource,
  type Source,
} from "@/lib/api";

const KINDS = ["arxiv", "rss", "url"] as const;
const HINTS: Record<string, string> = {
  arxiv: "a query, e.g. cat:cs.CL",
  rss: "a feed URL, e.g. https://blog.example/feed.xml",
  url: "a single page URL to drop in",
};

export default function Sources() {
  const [sources, setSources] = useState<Source[] | null>(null);
  const [kind, setKind] = useState<string>("arxiv");
  const [config, setConfig] = useState("");
  const [name, setName] = useState("");
  const [include, setInclude] = useState("");
  const [error, setError] = useState<string | null>(null);

  function refresh() {
    listSources()
      .then(setSources)
      .catch((e) => setError(String(e)));
  }

  useEffect(refresh, []);

  async function add() {
    if (!config.trim()) return;
    setError(null);
    try {
      await createSource({
        kind,
        config: config.trim(),
        name: name.trim() || undefined,
        include_keywords: include.trim() || undefined,
      });
      setConfig("");
      setName("");
      setInclude("");
      refresh();
    } catch (e) {
      setError(String(e));
    }
  }

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-3xl flex-col gap-6 px-4 py-10">
      <header className="flex flex-col gap-3">
        <Nav />
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Sources</h1>
          <p className="text-muted-foreground text-sm">
            The feeds and queries you subscribe to. Polling only ever pulls from
            these.
          </p>
        </div>
        {error && <p className="text-sm text-red-600">{error}</p>}
      </header>

      {/* Add a source */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Add a source</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-2">
          <div className="flex gap-2">
            <select
              value={kind}
              onChange={(e) => setKind(e.target.value)}
              className="border-input rounded-md border bg-transparent px-2 py-2 text-sm"
            >
              {KINDS.map((k) => (
                <option key={k} value={k}>
                  {k}
                </option>
              ))}
            </select>
            <input
              value={config}
              onChange={(e) => setConfig(e.target.value)}
              placeholder={HINTS[kind]}
              className="border-input flex-1 rounded-md border bg-transparent px-3 py-2 text-sm"
            />
          </div>
          <div className="flex gap-2">
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Name (optional)"
              className="border-input flex-1 rounded-md border bg-transparent px-3 py-2 text-sm"
            />
            <input
              value={include}
              onChange={(e) => setInclude(e.target.value)}
              placeholder="Must include (optional, comma-separated)"
              className="border-input flex-1 rounded-md border bg-transparent px-3 py-2 text-sm"
            />
          </div>
          <div>
            <Button onClick={add} disabled={!config.trim()}>
              Add source
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Existing sources */}
      <section className="flex flex-col gap-3">
        {sources?.length === 0 && (
          <p className="text-muted-foreground text-sm">
            No sources yet. Add one above — try arXiv <code>cat:cs.CL</code>.
          </p>
        )}
        {sources?.map((s) => (
          <Card key={s.id} className={s.enabled ? "" : "opacity-60"}>
            <CardHeader>
              <CardTitle className="text-base">{s.name}</CardTitle>
              <CardDescription>
                {s.kind} · <code>{s.config}</code>
                {s.include_keywords && <> · needs: {s.include_keywords}</>}
              </CardDescription>
            </CardHeader>
            <CardContent className="flex gap-2 pt-0">
              <Button
                size="sm"
                variant="secondary"
                onClick={() => toggleSource(s.id).then(refresh)}
              >
                {s.enabled ? "Disable" : "Enable"}
              </Button>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => deleteSource(s.id).then(refresh)}
              >
                Remove
              </Button>
            </CardContent>
          </Card>
        ))}
      </section>
    </main>
  );
}
