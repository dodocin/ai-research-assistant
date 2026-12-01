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
import {
  getThinkSetup,
  putThinkSetup,
  type ThinkSetup,
} from "@/lib/api";
import { readGamification, writeGamification } from "@/lib/gamification";
import {
  DEFAULT_THEME,
  readTheme,
  THEMES,
  type ThemeId,
  writeTheme,
} from "@/lib/theme";

// Representative colors for the picker swatches (the live tokens only exist
// under the active data-theme, so the preview uses fixed samples).
const THEME_SWATCH: Record<ThemeId, { bg: string; accent: string; ink: string }> = {
  workbench: { bg: "#f7f5f0", accent: "#b5792f", ink: "#2b2f3a" },
  macos: { bg: "#ffffff", accent: "#0a84ff", ink: "#1d1d1f" },
  obsidian: { bg: "#26242e", accent: "#a78bfa", ink: "#e9e6f2" },
  retro: { bg: "#efe7d3", accent: "#9c3b1b", ink: "#3a2f22" },
  pixel: { bg: "#14152a", accent: "#39e6b0", ink: "#e7f6f0" },
};

export default function Settings() {
  const [personas, setPersonas] = useState<Persona[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [savedId, setSavedId] = useState<number | null>(null);
  const [nk, setNk] = useState("");
  const [nl, setNl] = useState("");
  const [nf, setNf] = useState("");
  const [game, setGame] = useState(false);
  const [think, setThink] = useState<ThinkSetup | null>(null);
  const [thinkSaved, setThinkSaved] = useState(false);
  const [theme, setTheme] = useState<ThemeId>(DEFAULT_THEME);
  useEffect(() => setTheme(readTheme()), []);

  function pickTheme(id: ThemeId) {
    setTheme(id);
    writeTheme(id); // applies immediately, app-wide
  }

  function refresh() {
    listPersonas()
      .then(setPersonas)
      .catch((e) => setError(String(e)));
    getThinkSetup()
      .then(setThink)
      .catch(() => setThink(null));
  }
  useEffect(refresh, []);
  useEffect(() => setGame(readGamification()), []);

  async function saveThink() {
    if (!think) return;
    try {
      setThink(await putThinkSetup(think));
      setThinkSaved(true);
      setTimeout(() => setThinkSaved(false), 1500);
    } catch (e) {
      setError(String(e));
    }
  }

  function toggleGame() {
    const next = !game;
    setGame(next);
    writeGamification(next);
  }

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

      {/* Design — swap the whole look, applied instantly and remembered */}
      <Card>
        <CardContent className="flex flex-col gap-3 pt-4">
          <div>
            <p className="text-sm font-medium">Design</p>
            <p className="text-muted-foreground text-sm">
              The whole app reskins instantly and remembers your pick. Same
              layout, different world.
            </p>
          </div>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            {THEMES.map((t) => {
              const sw = THEME_SWATCH[t.id];
              const selected = theme === t.id;
              return (
                <button
                  key={t.id}
                  onClick={() => pickTheme(t.id)}
                  className={`flex items-center gap-3 rounded-lg border p-3 text-left transition ${
                    selected
                      ? "border-primary ring-primary/40 ring-2"
                      : "border-input hover:border-primary/50"
                  }`}
                >
                  <span
                    className="flex size-9 shrink-0 items-center justify-center rounded-md border"
                    style={{ background: sw.bg, borderColor: sw.ink + "22" }}
                    aria-hidden
                  >
                    <span
                      className="size-4 rounded-full"
                      style={{ background: sw.accent }}
                    />
                  </span>
                  <span className="flex flex-col">
                    <span className="flex items-center gap-2 text-sm font-medium">
                      {t.label}
                      {selected && (
                        <span className="text-primary text-xs">● active</span>
                      )}
                    </span>
                    <span className="text-muted-foreground text-xs">{t.blurb}</span>
                  </span>
                </button>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* Gamification toggle — off by default, visible */}
      <Card>
        <CardContent className="flex items-center justify-between gap-3 pt-4">
          <div>
            <p className="text-sm font-medium">Gamification</p>
            <p className="text-muted-foreground text-sm">
              Off by default. Turn it on to show a deep-reads count, a thinking-
              moves tally, and points on your Insights page. No badges or
              streaks — and reading never assumes you want this.
            </p>
          </div>
          <Button variant={game ? "default" : "secondary"} onClick={toggleGame}>
            {game ? "On" : "Off"}
          </Button>
        </CardContent>
      </Card>

      {/* Think setup — steer each learning mode */}
      {think && (
        <Card>
          <CardContent className="flex flex-col gap-3 pt-4">
            <div>
              <p className="text-sm font-medium">Think setup</p>
              <p className="text-muted-foreground text-sm">
                Extra guidance for each learning mode, appended to the prompt — so
                you steer the flavor (e.g. “favor intuition and reasoning over
                recalling numbers”, or “keep what-ifs concrete”).
              </p>
            </div>
            {(
              [
                ["quiz", "Quiz"],
                ["what_if", "What if"],
                ["push_back", "Push back"],
              ] as const
            ).map(([k, label]) => (
              <label key={k} className="flex flex-col gap-1 text-sm">
                <span className="text-muted-foreground text-xs">{label}</span>
                <textarea
                  value={think[k]}
                  onChange={(e) => setThink({ ...think, [k]: e.target.value })}
                  rows={2}
                  className={input}
                  placeholder="optional guidance…"
                />
              </label>
            ))}
            <div>
              <Button size="sm" onClick={saveThink}>
                {thinkSaved ? "Saved ✓" : "Save Think setup"}
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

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
