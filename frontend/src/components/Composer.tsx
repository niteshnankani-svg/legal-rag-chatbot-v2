"use client";

import { useEffect, useId, useRef } from "react";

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
      className="border-t border-slate-200 bg-white"
      onSubmit={(event) => {
        event.preventDefault();
        if (!waiting) onSubmit();
      }}
    >
      <div className="mx-auto w-full max-w-3xl px-4 py-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
        <label htmlFor={fieldId} className="sr-only">
          Your question
        </label>
        <div className="flex items-end gap-2">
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
            className="max-h-40 min-h-12 flex-1 resize-none rounded-2xl border border-slate-300 bg-white px-4 py-3 text-base leading-relaxed text-slate-900 placeholder:text-slate-500 disabled:cursor-not-allowed disabled:bg-slate-100"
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
            className="inline-flex min-h-12 items-center justify-center rounded-full bg-[#1e3a8a] px-5 text-base font-semibold text-white hover:bg-[#172554] disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-600"
          >
            Send
          </button>
        </div>
        <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
          <p id={hintId} className="text-sm text-slate-600">
            Enter to send. Shift+Enter for a new line.
          </p>
          {length > 1600 ? (
            <p className="text-sm text-slate-600">{length} / 2000</p>
          ) : null}
        </div>
        {error ? (
          <p id={errorId} role="alert" className="mt-2 text-sm font-medium text-red-800">
            {error}
          </p>
        ) : null}
      </div>
    </form>
  );
}
