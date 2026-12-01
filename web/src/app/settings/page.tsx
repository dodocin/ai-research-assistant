"use client";

import { useEffect, useState } from "react";

import { Nav } from "@/components/nav";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  createPersona,
  deletePersona,
  listPersonas,
  updatePersona,
  type Persona,
} from "@/lib/api";

export default function Settings() {
  const [personas, setPersonas] = useState<Persona[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [savedId, setSavedId] = useState<number | null>(null);
  const [nk, setNk] = useState("");
  const [nl, setNl] = useState("");
  const [nf, setNf] = useState("");

  function refresh() {
    listPersonas()
      .then(setPersonas)
      .catch((e) => setError(String(e)));
  }
  useEffect(refresh, []);

  function edit(id: number, field: "label" | "focus", value: string) {
    setPersonas((xs) => xs.map((p) => (p.id === id ? { ...p, [field]: value } : p)));
  }
  async function save(p: Persona) {
    try {
      await updatePersona(p.id, { label: p.label, focus: p.focus });
      setSavedId(p.id);
      setTimeout(() => setSavedId(null), 1500);
    } catch (e) {
      setError(String(e));
    }
  }
  async function remove(id: number) {
    if (!confirm("Remove this persona?")) return;
    try {
      await deletePersona(id);
      refresh();
    } catch (e) {
      setError(String(e));
    }
  }
  async function add() {
    if (!nk.trim() || !nl.trim() || !nf.trim()) return;
    try {
      await createPersona({ key: nk.trim(), label: nl.trim(), focus: nf.trim() });
      setNk("");
      setNl("");
      setNf("");
      refresh();
    } catch (e) {
      setError(String(e));
    }
  }

  const input =
    "border-input w-full rounded-md border bg-transparent px-3 py-2 text-sm";

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-3xl flex-col gap-6 px-4 py-10">
      <header className="flex flex-col gap-3">
        <Nav />
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Settings</h1>
          <p className="text-muted-foreground text-sm">
            Reader personas — the lenses used for summaries. The{" "}
            <em>focus</em> text is exactly what the model is told, so edit it to
            make each summary yours.
          </p>
        </div>
        {error && <p className="text-sm text-red-600">{error}</p>}
      </header>

      <section className="flex flex-col gap-3">
        {personas.map((p) => (
          <Card key={p.id}>
            <CardContent className="flex flex-col gap-2 pt-4">
              <div className="text-muted-foreground text-xs">
                key: <code>{p.key}</code>
              </div>
              <input
                value={p.label}
                onChange={(e) => edit(p.id, "label", e.target.value)}
                className={input}
                placeholder="Label"
              />
              <textarea
                value={p.focus}
                onChange={(e) => edit(p.id, "focus", e.target.value)}
                rows={3}
                className={input}
                placeholder="What this reader focuses on…"
              />
              <div className="flex gap-2">
                <Button size="sm" onClick={() => save(p)}>
                  {savedId === p.id ? "Saved ✓" : "Save"}
                </Button>
                <Button size="sm" variant="secondary" onClick={() => remove(p.id)}>
                  Remove
                </Button>
              </div>
            </CardContent>
          </Card>
        ))}
      </section>

      <section className="flex flex-col gap-2">
        <h2 className="text-sm font-medium">Add a persona</h2>
        <div className="flex gap-2">
          <input
            value={nk}
            onChange={(e) => setNk(e.target.value)}
            placeholder="key (e.g. researcher)"
            className={input}
          />
          <input
            value={nl}
            onChange={(e) => setNl(e.target.value)}
            placeholder="Label"
            className={input}
          />
        </div>
        <textarea
          value={nf}
          onChange={(e) => setNf(e.target.value)}
          rows={2}
          placeholder="Focus — what this reader cares about…"
          className={input}
        />
        <div>
          <Button onClick={add} disabled={!nk.trim() || !nl.trim() || !nf.trim()}>
            Add persona
          </Button>
        </div>
      </section>
    </main>
  );
}
