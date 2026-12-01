"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import {
  gradeQuiz,
  startThink,
  type QuizGrade,
  type ThinkExchange,
} from "@/lib/api";

// C2 ships quiz; what_if and push_back light up in C3.
const MODES: { key: string; label: string; ready: boolean }[] = [
  { key: "quiz", label: "Quiz", ready: true },
  { key: "what_if", label: "What if", ready: false },
  { key: "push_back", label: "Push back", ready: false },
];

export function ThinkPanel({
  documentId,
  onCite,
}: {
  documentId: number;
  onCite: (page: number) => void;
}) {
  const [exchange, setExchange] = useState<ThinkExchange | null>(null);
  const [answers, setAnswers] = useState<number[]>([]);
  const [confidences, setConfidences] = useState<(string | null)[]>([]);
  const [grade, setGrade] = useState<QuizGrade | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function start() {
    setLoading(true);
    setError(null);
    setGrade(null);
    try {
      const ex = await startThink(documentId, "quiz");
      setExchange(ex);
      setAnswers(Array(ex.questions.length).fill(-1));
      setConfidences(Array(ex.questions.length).fill(null));
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }

  async function submit() {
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

  const allAnswered = answers.length > 0 && answers.every((a) => a >= 0);

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto p-4">
      <div className="flex items-center gap-1.5">
        {MODES.map((m) => (
          <button
            key={m.key}
            disabled={!m.ready}
            onClick={m.ready ? start : undefined}
            className={
              m.ready
                ? "bg-muted hover:bg-muted/70 rounded px-2.5 py-1 text-xs"
                : "text-muted-foreground/50 rounded px-2.5 py-1 text-xs"
            }
            title={m.ready ? "" : "coming soon"}
          >
            {m.label}
            {!m.ready && " · soon"}
          </button>
        ))}
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      {!exchange && !loading && (
        <p className="text-muted-foreground text-sm">
          Active reading: answer questions grounded in the document, mark your
          confidence, then see what you got and why — with the page it came from.
          Pick <strong>Quiz</strong> to start.
        </p>
      )}
      {loading && !grade && (
        <p className="text-muted-foreground text-sm">Thinking up questions…</p>
      )}

      {exchange && (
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
            <Button onClick={submit} disabled={!allAnswered || loading}>
              {loading ? "Grading…" : "Submit answers"}
            </Button>
          ) : (
            <div className="flex items-center gap-3">
              <span className="text-sm font-medium">
                Score: {grade.score}/{grade.total}
              </span>
              <Button size="sm" variant="secondary" onClick={start}>
                New quiz
              </Button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
