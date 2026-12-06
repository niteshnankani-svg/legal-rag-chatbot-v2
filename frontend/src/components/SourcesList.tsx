"use client";

import { useEffect, useRef } from "react";
import type { Source } from "@/lib/api";
import { orderSources } from "@/lib/chat";

type SourcesListProps = {
  sources: Source[];
  cited: string[];
  highlightedId: string | null;
};

export function SourcesList({ sources, cited, highlightedId }: SourcesListProps) {
  const listRef = useRef<HTMLElement>(null);
  const ordered = orderSources(sources, cited);

  useEffect(() => {
    if (!highlightedId || !listRef.current) return;
    const match = listRef.current.querySelector<HTMLElement>(
      `[data-source-id="${CSS.escape(highlightedId)}"]`,
    );
    match?.scrollIntoView({ block: "nearest" });
  }, [highlightedId]);

  if (ordered.length === 0) return null;

  return (
    <section ref={listRef} aria-label="Sources" className="mt-4">
      <h3 className="text-sm font-semibold tracking-wide text-slate-700 uppercase">Sources</h3>
      <ol className="mt-2 space-y-2">
        {ordered.map((source, index) => {
          const highlighted = highlightedId === source.id;
          return (
            <li
              key={`${source.id}-${index}`}
              data-source-id={source.id}
              className={`rounded-xl px-3 py-2 ${
                highlighted ? "bg-blue-50 ring-2 ring-[#1e3a8a]" : "bg-slate-50"
              }`}
            >
              <p className="text-sm font-semibold text-[#1e3a8a]">{source.id}</p>
              <p className="text-base leading-snug text-slate-800">{source.title}</p>
              {source.reason === "cross_ref" ? (
                <p className="mt-1 text-sm text-slate-600">referred to</p>
              ) : null}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
