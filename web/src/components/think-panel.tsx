"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import {
  gradeQuiz,
  respondThink,
  startThink,
  type QuizGrade,
  type ThinkExchange,
  type ThinkStep,
} from "@/lib/api";

const MODES = [
  { key: "quiz", label: "Quiz" },
  { key: "what_if", label: "What if" },
  { key: "push_back", label: "Push back" },
];

const MOVE_LABELS: Record<string, string> = {
  used_evidence: "used evidence",
  spotted_assumption: "spotted an assumption",
  considered_alternative: "considered an alternative",
  traced_consequence: "traced a consequence",
  made_connection: "made a connection",
  changed_mind: "changed your mind",
};

type Turn = { role: "you" | "claude"; text: string; step?: ThinkStep };

export function ThinkPanel({
  documentId,
  onCite,
}: {
  documentId: number;
  onCite: (page: number) => void;
}) {
  const [mode, setMode] = useState<string | null>(null);
  const [exchange, setExchange] = useState<ThinkExchange | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // quiz
  const [answers, setAnswers] = useState<number[]>([]);
  const [confidences, setConfidences] = useState<(string | null)[]>([]);
  const [grade, setGrade] = useState<QuizGrade | null>(null);
  // dialogue (what_if / push_back)
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [stance, setStance] = useState("hold");
  const [done, setDone] = useState(false);

  async function start(m: string) {
    setMode(m);
    setLoading(true);
    setError(null);
    setGrade(null);
    setTurns([]);
    setDone(false);
    try {
      const ex = await startThink(documentId, m);
      setExchange(ex);
      if (m === "quiz" && ex.questions) {
        setAnswers(Array(ex.questions.length).fill(-1));
        setConfidences(Array(ex.questions.length).fill(null));
      } else {
        setTurns([{ role: "claude", text: ex.prompt ?? "" }]);
      }
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }

  async function submitQuiz() {
    if (!exchange) return;
    setLoading(true);
    try {
      setGrade(await gradeQuiz(exchange.id, answers, confidences));
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }

  async function send(text: string) {
    const t = text.trim();
    if (!exchange || loading) return;
    if (t) setTurns((ts) => [...ts, { role: "you", text: t }]);
    setInput("");
    setLoading(true);
    try {
      const step = await respondThink(
        exchange.id,
        t,
        mode === "push_back" ? stance : undefined,
      );
      setTurns((ts) => [...ts, { role: "claude", text: step.reply, step }]);
      if (step.done) setDone(true);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }

  const allAnswered = answers.length > 0 && answers.every((a) => a >= 0);

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto p-4">
      <div className="flex items-center gap-1.5">
        {MODES.map((m) => (
          <button
            key={m.key}
            onClick={() => start(m.key)}
            className={
              mode === m.key
                ? "bg-primary text-primary-foreground rounded px-2.5 py-1 text-xs"
                : "bg-muted hover:bg-muted/70 rounded px-2.5 py-1 text-xs"
            }
          >
            {m.label}
          </button>
        ))}
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}
      {!mode && (
        <p className="text-muted-foreground text-sm">
          Active reading: Claude asks, you think. Pick a mode — a quiz, a “what
          if”, or a short push-back debate — grounded in this document.
        </p>
      )}
      {loading && turns.length === 0 && !grade && (
        <p className="text-muted-foreground text-sm">Thinking…</p>
      )}

      {/* Quiz */}
      {mode === "quiz" && exchange?.questions && (
        <div className="flex flex-col gap-4">
          {exchange.questions.map((q, i) => {
            const r = grade?.results[i];
            return (
              <div key={i} className="flex flex-col gap-1.5">
                <div className="flex items-baseline gap-2">
                  <span className="text-muted-foreground text-[10px] uppercase">
                    {q.difficulty}
                  </span>
                  <p className="text-sm font-medium">
                    {i + 1}. {q.prompt}
                  </p>
                </div>
                {q.options.map((opt, oi) => {
                  const chosen = answers[i] === oi;
                  const isKey = r && r.correct_index === oi;
                  const isWrong = r && chosen && !r.is_correct;
                  return (
                    <button
                      key={oi}
                      disabled={!!grade}
                      onClick={() =>
                        setAnswers((a) => a.map((v, j) => (j === i ? oi : v)))
                      }
                      className={`rounded border px-2 py-1 text-left text-sm ${
                        isKey
                          ? "border-green-500 bg-green-500/10"
                          : isWrong
                            ? "border-red-500 bg-red-500/10"
                            : chosen
                              ? "border-primary bg-primary/5"
                              : "border-input hover:bg-muted/50"
                      }`}
                    >
                      {opt}
                    </button>
                  );
                })}
                {!grade && (
                  <div className="flex gap-1.5 pt-0.5">
                    <span className="text-muted-foreground text-xs">Confidence:</span>
                    {["sure", "unsure"].map((c) => (
                      <button
                        key={c}
                        onClick={() =>
                          setConfidences((cs) =>
                            cs.map((v, j) => (j === i ? (v === c ? null : c) : v)),
                          )
                        }
                        className={
                          confidences[i] === c
                            ? "bg-primary text-primary-foreground rounded px-1.5 py-0.5 text-xs"
                            : "bg-muted text-muted-foreground rounded px-1.5 py-0.5 text-xs"
                        }
                      >
                        {c}
                      </button>
                    ))}
                  </div>
                )}
                {r && (
                  <p className="text-muted-foreground mt-0.5 text-xs">
                    {r.explanation}{" "}
                    {r.page != null && (
                      <button
                        onClick={() => onCite(r.page!)}
                        className="text-primary hover:underline"
                      >
                        (p.{r.page})
                      </button>
                    )}
                  </p>
                )}
              </div>
            );
          })}
          {!grade ? (
            <Button onClick={submitQuiz} disabled={!allAnswered || loading}>
              {loading ? "Grading…" : "Submit answers"}
            </Button>
          ) : (
            <div className="flex items-center gap-3">
              <span className="text-sm font-medium">
                Score: {grade.score}/{grade.total}
              </span>
              <Button size="sm" variant="secondary" onClick={() => start("quiz")}>
                New quiz
              </Button>
            </div>
          )}
        </div>
      )}

      {/* what_if / push_back dialogue */}
      {(mode === "what_if" || mode === "push_back") && (
        <div className="flex flex-col gap-3">
          {turns.map((t, i) => (
            <div key={i} className="flex flex-col gap-1">
              <p
                className={
                  t.role === "you"
                    ? "bg-muted self-end rounded-lg px-3 py-2 text-sm"
                    : "text-sm"
                }
              >
                {t.text}
              </p>
              {t.step && (
                <div className="flex flex-col gap-1">
                  {t.step.pages.length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {t.step.pages.map((p, k) => (
                        <button
                          key={k}
                          onClick={() => onCite(p)}
                          className="text-primary text-xs hover:underline"
                        >
                          p.{p}
                        </button>
                      ))}
                    </div>
                  )}
                  {t.step.moves.length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {t.step.moves.map((m, k) => (
                        <span
                          key={k}
                          title={`“${m.quote}”`}
                          className="rounded-full bg-green-500/15 px-2 py-0.5 text-xs text-green-700 dark:text-green-400"
                        >
                          ✓ {MOVE_LABELS[m.move] ?? m.move}
                        </span>
                      ))}
                    </div>
                  )}
                  {t.step.suggestion && (
                    <p className="text-muted-foreground text-xs">
                      Try: {t.step.suggestion}
                    </p>
                  )}
                  {t.step.done && t.step.strongest && (
                    <div className="border-muted mt-1 border-l-2 pl-2 text-xs">
                      <p>
                        <strong>Strongest:</strong> {t.step.strongest}
                      </p>
                      <p>
                        <strong>Weakest:</strong> {t.step.weakest}
                      </p>
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}

          {!done && (
            <div className="flex flex-col gap-2">
              {mode === "push_back" && turns.length > 1 && (
                <div className="flex gap-1.5">
                  {[
                    ["hold", "hold my view"],
                    ["changed", "changed my mind"],
                  ].map(([v, label]) => (
                    <button
                      key={v}
                      onClick={() => setStance(v)}
                      className={
                        stance === v
                          ? "bg-primary text-primary-foreground rounded px-2 py-0.5 text-xs"
                          : "bg-muted text-muted-foreground rounded px-2 py-0.5 text-xs"
                      }
                    >
                      {label}
                    </button>
                  ))}
                </div>
              )}
              <textarea
                value={input}
                onChange={(e) => setInput(e.target.value)}
                rows={2}
                placeholder={
                  mode === "what_if"
                    ? "Your prediction first…"
                    : "Your response…"
                }
                className="border-input rounded-md border bg-transparent px-3 py-2 text-sm"
              />
              <div className="flex gap-2">
                <Button size="sm" onClick={() => send(input)} disabled={loading || !input.trim()}>
                  {loading ? "…" : mode === "what_if" ? "Share my prediction" : "Respond"}
                </Button>
                {mode === "what_if" && (
                  <button
                    onClick={() => send("")}
                    className="text-muted-foreground text-xs hover:underline"
                  >
                    show me instead
                  </button>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
