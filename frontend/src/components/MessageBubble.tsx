"use client";

import { useState } from "react";
import { AnswerBody } from "@/components/AnswerBody";
import { AlertIcon, ScaleIcon, ShieldIcon } from "@/components/Icons";
import { SourcesList } from "@/components/SourcesList";
import type { ChatMessage } from "@/lib/chat";

type MessageBubbleProps = {
  message: ChatMessage;
};

export function MessageBubble({ message }: MessageBubbleProps) {
  const [highlightedId, setHighlightedId] = useState<string | null>(null);
  const [sourcesOpen, setSourcesOpen] = useState(false);

  if (message.role === "user") {
    return (
      <div className="animate-rise flex justify-end">
        <div className="max-w-[85%] rounded-2xl rounded-ee-md bg-brand px-4 py-3 text-base leading-relaxed text-white shadow-sm sm:max-w-[75%]">
          <p className="whitespace-pre-wrap">{message.text}</p>
        </div>
      </div>
    );
  }

  if (message.isError) {
    return (
      <article
        className="animate-rise flex max-w-[44rem] gap-3 rounded-2xl rounded-es-md border border-red-200 bg-red-50 px-4 py-3 text-base leading-relaxed text-red-950"
        aria-label="Error"
      >
        <AlertIcon className="mt-0.5 size-5 shrink-0 text-red-700" />
        <div className="space-y-2">
          {message.text.split(/\n{2,}/).map((block, index) => (
            <p key={index} className="whitespace-pre-wrap">
              {block}
            </p>
          ))}
        </div>
      </article>
    );
  }

  function toggleCitation(id: string) {
    const next = highlightedId === id ? null : id;
    setHighlightedId(next);
    if (next) setSourcesOpen(true);
  }

  return (
    <article
      className="animate-rise card-shadow max-w-[44rem] rounded-2xl rounded-es-md border border-slate-200 bg-white px-4 py-4 sm:px-6 sm:py-5"
      aria-label="Answer"
    >
      <div className="mb-3 flex items-center gap-2" aria-hidden="true">
        <span className="flex size-6 items-center justify-center rounded-md bg-navy text-saffron-light">
          <ScaleIcon className="size-3.5" />
        </span>
        <span className="text-xs font-semibold tracking-[0.12em] text-slate-600 uppercase">
          Answer
        </span>
      </div>

      <AnswerBody
        text={message.text}
        highlightedId={highlightedId}
        onToggleCitation={toggleCitation}
      />

      <SourcesList
        sources={message.sources}
        cited={message.cited}
        highlightedId={highlightedId}
        open={sourcesOpen}
        onOpenChange={setSourcesOpen}
      />

      <p className="mt-4 flex items-start gap-2 rounded-lg bg-slate-50 px-3 py-2 text-sm leading-relaxed text-slate-700">
        <ShieldIcon className="mt-0.5 size-4 shrink-0 text-brand" />
        <span>{message.note}</span>
      </p>

      <details className="mt-3 text-sm text-slate-600">
        <summary className="inline-flex min-h-8 cursor-pointer items-center rounded-md font-medium text-slate-700 hover:text-brand">
          Details
        </summary>
        <div className="mt-2 space-y-1 rounded-xl bg-slate-50 px-3 py-2">
          <p>Cache: {message.cache ?? "none"}</p>
          {Object.keys(message.timingsMs).length > 0 ? (
            <ul>
              {Object.entries(message.timingsMs).map(([step, ms]) => (
                <li key={step}>
                  {step.replace(/_/g, " ")}: {ms} ms
                </li>
              ))}
            </ul>
          ) : (
            <p>No timings returned.</p>
          )}
        </div>
      </details>
    </article>
  );
}
