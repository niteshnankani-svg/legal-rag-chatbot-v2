"use client";

import { useEffect, useState } from "react";
import { CheckIcon } from "@/components/Icons";

// The order the server sends steps in, and the boxes we show.
// A box is ticked once the step named in "after" has arrived.
const ORDER = ["rewrite", "embed", "search", "rerank", "sections", "answer"];
const STEPS = [
  { after: "rewrite", label: "Understanding your question" },
  { after: "search", label: "Finding similar passages" },
  { after: "rerank", label: "Comparing the closest sections (this can take ~30 s)" },
  { after: "sections", label: "Gathering the full sections" },
  { after: "answer", label: "Writing the answer and checking citations" },
];

function boxesTicked(step: string | null): number {
  const reached = step ? ORDER.indexOf(step) : -1;
  return STEPS.filter((box) => ORDER.indexOf(box.after) <= reached).length;
}

function useElapsedSeconds(): number {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const started = Date.now();
    const timer = window.setInterval(
      () => setSeconds(Math.floor((Date.now() - started) / 1000)),
      1000,
    );
    return () => window.clearInterval(timer);
  }, []);
  return seconds;
}

function formatElapsed(seconds: number): string {
  if (seconds < 60) return `${seconds} s`;
  return `${Math.floor(seconds / 60)} min ${String(seconds % 60).padStart(2, "0")} s`;
}

export function ProgressChecklist({ step }: { step: string | null }) {
  const seconds = useElapsedSeconds();
  const ticked = boxesTicked(step);
  const slow = seconds >= 45;

  return (
    <div
      role="status"
      className="animate-rise card-shadow overflow-hidden rounded-2xl border border-slate-200 bg-white"
    >
      <div className="relative h-1 overflow-hidden bg-slate-100 sheen" aria-hidden="true">
        <div
          className="h-full rounded-r-full bg-gradient-to-r from-brand to-saffron transition-[width] duration-700 ease-out"
          style={{ width: `${Math.max(6, (ticked / STEPS.length) * 100)}%` }}
        />
      </div>

      <div className="px-4 py-4 sm:px-5">
        <div className="mb-4 flex items-baseline justify-between gap-3">
          <p className="font-serif text-lg font-semibold text-navy">Searching the law</p>
          <p
            aria-hidden="true"
            className="text-sm font-medium tabular-nums text-slate-600"
            title="Time elapsed"
          >
            {formatElapsed(seconds)}
          </p>
        </div>

        <ol>
          {STEPS.map((box, i) => {
            const done = i < ticked;
            const now = i === ticked;
            const last = i === STEPS.length - 1;
            return (
              <li key={box.after} className="relative flex gap-3">
                <span className="flex flex-col items-center">
                  <span className="relative flex size-6 shrink-0 items-center justify-center">
                    {now ? (
                      <span
                        aria-hidden="true"
                        className="animate-pulse-ring absolute inset-0 rounded-full border-2 border-saffron"
                      />
                    ) : null}
                    <span
                      aria-hidden="true"
                      className={`relative flex size-6 items-center justify-center rounded-full border-2 ${
                        done
                          ? "border-brand bg-brand text-white"
                          : now
                            ? "border-saffron bg-saffron-soft"
                            : "border-slate-300 bg-white"
                      }`}
                    >
                      {done ? (
                        <CheckIcon className="size-3.5" />
                      ) : now ? (
                        <span className="size-2 rounded-full bg-saffron" />
                      ) : null}
                    </span>
                  </span>
                  {last ? null : (
                    <span
                      aria-hidden="true"
                      className={`my-1 min-h-4 w-0.5 flex-1 rounded-full ${
                        done ? "bg-brand" : "bg-slate-200"
                      }`}
                    />
                  )}
                </span>
                <div className={`min-w-0 pb-3 ${last ? "pb-0" : ""}`}>
                  <p
                    className={`text-base leading-6 ${
                      done
                        ? "text-slate-600"
                        : now
                          ? "font-semibold text-slate-900"
                          : "text-slate-500"
                    }`}
                  >
                    <span className="sr-only">{done ? "Done: " : now ? "In progress: " : "Next: "}</span>
                    {box.label}
                  </p>
                  {now && box.after === "rerank" ? (
                    <p className="mt-0.5 text-sm text-saffron-ink">
                      This is the longest step. Still working, please keep this page open.
                    </p>
                  ) : null}
                </div>
              </li>
            );
          })}
        </ol>

        {slow ? (
          <p className="mt-3 rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700">
            Taking a little longer than usual. Your question is still being worked on.
          </p>
        ) : null}
      </div>
    </div>
  );
}
