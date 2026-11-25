"use client";

import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";

// A deliberately simple gate for the live (deployed) version: one shared code.
// Not real auth — it just keeps the public URL from being wide open. If no
// NEXT_PUBLIC_PASSCODE is set (e.g. local dev), there is no gate.
const PASSCODE = process.env.NEXT_PUBLIC_PASSCODE;
const STORAGE_KEY = "radar-unlocked";

export function PasscodeGate({ children }: { children: React.ReactNode }) {
  const [unlocked, setUnlocked] = useState(false);
  const [ready, setReady] = useState(false);
  const [entry, setEntry] = useState("");
  const [wrong, setWrong] = useState(false);

  useEffect(() => {
    if (!PASSCODE) {
      setUnlocked(true);
    } else {
      try {
        if (localStorage.getItem(STORAGE_KEY) === PASSCODE) setUnlocked(true);
      } catch {
        // localStorage may be unavailable; fall through to the prompt.
      }
    }
    setReady(true);
  }, []);

  function submit() {
    if (entry === PASSCODE) {
      try {
        localStorage.setItem(STORAGE_KEY, entry);
      } catch {
        // ignore — still unlock for this session
      }
      setUnlocked(true);
    } else {
      setWrong(true);
    }
  }

  if (!ready) return null;
  if (unlocked) return <>{children}</>;

  return (
    <main className="mx-auto flex min-h-screen max-w-sm flex-col justify-center gap-4 px-4">
      <h1 className="text-xl font-semibold">AI Research Radar</h1>
      <p className="text-muted-foreground text-sm">
        Enter the passcode to continue.
      </p>
      <div className="flex gap-2">
        <input
          type="password"
          value={entry}
          onChange={(e) => {
            setEntry(e.target.value);
            setWrong(false);
          }}
          onKeyDown={(e) => e.key === "Enter" && submit()}
          placeholder="Passcode"
          className="border-input focus-visible:ring-ring flex-1 rounded-md border bg-transparent px-3 py-2 text-sm outline-none focus-visible:ring-2"
        />
        <Button onClick={submit}>Enter</Button>
      </div>
      {wrong && <p className="text-sm text-red-600">Wrong passcode.</p>}
    </main>
  );
}
