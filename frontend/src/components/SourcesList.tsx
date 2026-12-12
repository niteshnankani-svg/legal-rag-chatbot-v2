"use client";

import { useEffect, useId, useRef } from "react";
import { ChevronDownIcon, FileTextIcon } from "@/components/Icons";
import type { Source } from "@/lib/api";
import { orderSources } from "@/lib/chat";

type SourcesListProps = {
  sources: Source[];
  cited: string[];
  highlightedId: string | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
};

function SourceRow({ source, highlighted }: { source: Source; highlighted: boolean }) {
  return (
    <li
      data-source-id={source.id}
      className={`rounded-xl border px-3 py-2.5 transition-colors ${
        highlighted
          ? "border-saffron bg-saffron-soft ring-2 ring-saffron/60"
          : "border-slate-200 bg-white"
      }`}
    >
      <div className="flex flex-wrap items-center gap-2">
        <p className="rounded-md bg-indigo-50 px-2 py-0.5 text-sm font-semibold text-brand">
          {source.id}
        </p>
        {source.reason === "cross_ref" ? (
          <p className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
            referred to
          </p>
        ) : null}
      </div>
      <p className="mt-1 text-base leading-snug text-slate-800">{source.title}</p>
    </li>
  );
}

export function SourcesList({
  sources,
  cited,
  highlightedId,
  open,
  onOpenChange,
}: SourcesListProps) {
  const listRef = useRef<HTMLElement>(null);
  const panelId = useId();
  const ordered = orderSources(sources, cited);

  useEffect(() => {
    if (!highlightedId || !listRef.current) return;
    const match = listRef.current.querySelector<HTMLElement>(
      `[data-source-id="${CSS.escape(highlightedId)}"]`,
    );
    match?.scrollIntoView({ block: "nearest" });
  }, [highlightedId, open]);

  if (ordered.length === 0) return null;

  const citedSet = new Set(cited);
  const citedSources = ordered.filter((s) => citedSet.has(s.id));
  const otherSources = ordered.filter((s) => !citedSet.has(s.id));

  return (
    <section ref={listRef} aria-label="Sources" className="mt-5 border-t border-slate-200 pt-3">
      <h3 className="text-sm font-semibold tracking-wide text-slate-700 uppercase">
        <button
          type="button"
          aria-expanded={open}
          aria-controls={panelId}
          onClick={() => onOpenChange(!open)}
          className="-mx-2 flex min-h-11 w-[calc(100%+1rem)] cursor-pointer items-center gap-2 rounded-lg px-2 text-left uppercase hover:bg-slate-50"
        >
          <FileTextIcon className="size-4 text-brand" />
          <span>Sources</span>
          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700 normal-case">
            {ordered.length}
          </span>
          <ChevronDownIcon
            className={`ml-auto size-4 text-slate-600 transition-transform ${open ? "rotate-180" : ""}`}
          />
        </button>
      </h3>

      {open ? (
        <div id={panelId} className="animate-rise mt-2 space-y-4">
          {citedSources.length > 0 ? (
            <div>
              <p className="mb-2 text-xs font-semibold tracking-wide text-slate-600 uppercase">
                Cited in this answer
              </p>
              <ol className="space-y-2">
                {citedSources.map((source, index) => (
                  <SourceRow
                    key={`${source.id}-${index}`}
                    source={source}
                    highlighted={highlightedId === source.id}
                  />
                ))}
              </ol>
            </div>
          ) : null}
          {otherSources.length > 0 ? (
            <div>
              <p className="mb-2 text-xs font-semibold tracking-wide text-slate-600 uppercase">
                {citedSources.length > 0 ? "Also consulted" : "Consulted"}
              </p>
              <ol className="space-y-2">
                {otherSources.map((source, index) => (
                  <SourceRow
                    key={`${source.id}-${index}`}
                    source={source}
                    highlighted={highlightedId === source.id}
                  />
                ))}
              </ol>
            </div>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
