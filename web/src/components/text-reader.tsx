"use client";

import { useEffect, useRef } from "react";

// Renders a web article's extracted text, highlighting the cited span when a
// citation is clicked. Normal DOM text (not a PDF text layer), so highlighting
// is a plain <mark>.
export function TextReader({
  text,
  highlightSpan,
}: {
  text: string;
  highlightSpan: string | null;
}) {
  const markRef = useRef<HTMLElement>(null);

  useEffect(() => {
    if (highlightSpan) {
      markRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }, [highlightSpan]);

  const idx = highlightSpan ? text.indexOf(highlightSpan) : -1;

  return (
    <article className="mx-auto max-w-2xl text-[15px] leading-7 whitespace-pre-wrap">
      {idx === -1 || !highlightSpan ? (
        text
      ) : (
        <>
          {text.slice(0, idx)}
          <mark ref={markRef} className="radar-hl-text">
            {text.slice(idx, idx + highlightSpan.length)}
          </mark>
          {text.slice(idx + highlightSpan.length)}
        </>
      )}
    </article>
  );
}
