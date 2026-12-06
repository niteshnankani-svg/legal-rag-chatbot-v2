"use client";

import { useState } from "react";
import { CitationChip } from "@/components/CitationChip";
import { SourcesList } from "@/components/SourcesList";
import type { ChatMessage } from "@/lib/chat";
import { parseAnswer } from "@/lib/citations";

type MessageBubbleProps = {
  message: ChatMessage;
};

function RichText({ text }: { text: string }) {
  const pieces = text.split(/(\*\*[^*]+\*\*)/g);
  return pieces.map((piece, index) => {
    if (piece.startsWith("**") && piece.endsWith("**") && piece.length > 4) {
      return <strong key={index}>{piece.slice(2, -2)}</strong>;
    }
    return <span key={index}>{piece}</span>;
  });
}

export function MessageBubble({ message }: MessageBubbleProps) {
  const [highlightedId, setHighlightedId] = useState<string | null>(null);

  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-2xl rounded-ee-md bg-[#1e3a8a] px-4 py-3 text-base leading-relaxed text-white">
          <p className="whitespace-pre-wrap">{message.text}</p>
        </div>
      </div>
    );
  }

  const blocks = message.text.split(/\n{2,}/);

  return (
    <article
      className={`max-w-[42rem] rounded-2xl rounded-es-md border px-4 py-3 text-base leading-relaxed ${
        message.isError
          ? "border-red-200 bg-red-50 text-red-950"
          : "border-slate-200 bg-white text-slate-900 shadow-sm"
      }`}
      aria-label={message.isError ? "Error" : "Answer"}
    >
      <div className="space-y-3">
        {blocks.map((block, blockIndex) => (
          <p key={blockIndex} className="whitespace-pre-wrap">
            {message.isError
              ? block
              : parseAnswer(block).map((part, partIndex) =>
                  part.type === "text" ? (
                    <RichText key={partIndex} text={part.text} />
                  ) : (
                    <CitationChip
                      key={`${part.id}-${partIndex}`}
                      label={part.label}
                      active={highlightedId === part.id}
                      onSelect={() =>
                        setHighlightedId((current) => (current === part.id ? null : part.id))
                      }
                    />
                  ),
                )}
          </p>
        ))}
      </div>

      {message.isError ? null : (
        <>
          <SourcesList
            sources={message.sources}
            cited={message.cited}
            highlightedId={highlightedId}
          />
          <p className="mt-3 text-sm leading-relaxed text-slate-600">{message.note}</p>
          <details className="mt-3 text-sm text-slate-600">
            <summary className="cursor-pointer rounded-md font-medium text-slate-700">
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
        </>
      )}
    </article>
  );
}
