"use client";

import { useEffect, useId, useRef } from "react";
import { ArrowUpIcon } from "@/components/Icons";

type ComposerProps = {
  value: string;
  waiting: boolean;
  error: string | null;
  onChange: (value: string) => void;
  onSubmit: () => void;
};

export function Composer({ value, waiting, error, onChange, onSubmit }: ComposerProps) {
  const fieldId = useId();
  const errorId = useId();
  const hintId = useId();
  const fieldRef = useRef<HTMLTextAreaElement>(null);
  const length = [...value.trim()].length;

  useEffect(() => {
    const field = fieldRef.current;
    if (!field) return;
    field.style.height = "0px";
    field.style.height = `${Math.min(field.scrollHeight, 160)}px`;
  }, [value]);

  const wasWaiting = useRef(false);
  useEffect(() => {
    if (wasWaiting.current && !waiting) fieldRef.current?.focus();
    wasWaiting.current = waiting;
  }, [waiting]);

  return (
    <form
      className="border-t border-slate-200/80 bg-paper/90 backdrop-blur"
      onSubmit={(event) => {
        event.preventDefault();
        if (!waiting) onSubmit();
      }}
    >
      <div className="mx-auto w-full max-w-3xl px-4 py-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
        <label htmlFor={fieldId} className="sr-only">
          Your question
        </label>
        <div
          className={`card-shadow flex items-end gap-2 rounded-3xl border bg-white p-1.5 pl-4 transition-shadow focus-within:border-brand focus-within:ring-2 focus-within:ring-brand ${
            error ? "border-red-400" : "border-slate-300"
          } ${waiting ? "bg-slate-50" : ""}`}
        >
          <textarea
            ref={fieldRef}
            id={fieldId}
            name="question"
            rows={2}
            value={value}
            disabled={waiting}
            placeholder="Ask about BNS, BNSS, BSA, or the DPDP Act"
            enterKeyHint="send"
            autoComplete="off"
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? `${hintId} ${errorId}` : hintId}
            className="max-h-40 min-h-12 flex-1 resize-none bg-transparent py-3 text-base leading-relaxed text-slate-900 outline-none focus-visible:outline-none placeholder:text-slate-500 disabled:cursor-not-allowed disabled:text-slate-500"
            onChange={(event) => onChange(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                if (!waiting) onSubmit();
              }
            }}
          />
          <button
            type="submit"
            disabled={waiting || value.trim().length === 0}
            className="inline-flex min-h-12 min-w-12 cursor-pointer items-center justify-center gap-1.5 rounded-full bg-brand px-3 text-base font-semibold text-white transition-colors hover:bg-brand-dark disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-700 sm:px-5"
          >
            <ArrowUpIcon className="size-5" />
            <span className="max-sm:sr-only">Send</span>
          </button>
        </div>
        <div className="mt-2 flex flex-wrap items-center justify-between gap-2 px-2">
          <p id={hintId} className="text-sm text-slate-700 max-sm:sr-only">
            Enter to send. Shift+Enter for a new line.
          </p>
          {length > 1600 ? (
            <p className="text-sm text-slate-700">{length} / 2000</p>
          ) : null}
        </div>
        {error ? (
          <p id={errorId} role="alert" className="mt-1 px-2 text-sm font-medium text-red-800">
            {error}
          </p>
        ) : null}
      </div>
    </form>
  );
}
