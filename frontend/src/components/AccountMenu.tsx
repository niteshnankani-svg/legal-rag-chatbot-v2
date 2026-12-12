"use client";

import type { Session } from "@supabase/supabase-js";
import { useEffect, useId, useRef, useState } from "react";
import { LogOutIcon } from "@/components/Icons";

type AccountMenuProps = {
  session: Session | null;
  onSignOut: () => void;
};

function text(value: unknown): string | null {
  return typeof value === "string" && value.trim() ? value.trim() : null;
}

export function AccountMenu({ session, onSignOut }: AccountMenuProps) {
  const [open, setOpen] = useState(false);
  const [brokenPhoto, setBrokenPhoto] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const panelId = useId();

  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: PointerEvent) {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) setOpen(false);
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
        buttonRef.current?.focus();
      }
    }
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const user = session?.user;
  const meta: Record<string, unknown> = user?.user_metadata ?? {};
  const email = text(user?.email);
  const name = text(meta.full_name) ?? text(meta.name);
  const photo = text(meta.avatar_url) ?? text(meta.picture);
  const initial = (name ?? email ?? "?").slice(0, 1).toUpperCase();

  return (
    <div ref={rootRef} className="relative">
      <button
        ref={buttonRef}
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        aria-label={`Account${email ? `: ${email}` : ""}`}
        onClick={() => setOpen((value) => !value)}
        className="flex size-11 cursor-pointer items-center justify-center rounded-full"
      >
        <span className="flex size-9 items-center justify-center overflow-hidden rounded-full bg-saffron-soft text-sm font-semibold text-saffron-ink ring-2 ring-white/25">
          {photo && !brokenPhoto ? (
            // Google profile photos come from another site, so a plain <img> is the right tool.
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={photo}
              alt=""
              referrerPolicy="no-referrer"
              className="size-full object-cover"
              onError={() => setBrokenPhoto(true)}
            />
          ) : (
            initial
          )}
        </span>
      </button>

      {open ? (
        <div
          id={panelId}
          className="animate-rise absolute right-0 top-full z-30 mt-2 w-64 max-w-[calc(100vw-2rem)] rounded-2xl border border-slate-200 bg-white p-2 text-slate-900 shadow-xl"
        >
          <div className="px-3 py-2">
            <p className="text-xs font-semibold tracking-wide text-slate-600 uppercase">
              Signed in as
            </p>
            {name ? <p className="mt-0.5 truncate text-sm font-semibold">{name}</p> : null}
            <p className="truncate text-sm text-slate-700">{email ?? "Your Google account"}</p>
          </div>
          <button
            type="button"
            onClick={() => {
              setOpen(false);
              onSignOut();
            }}
            className="flex min-h-11 w-full cursor-pointer items-center gap-2 rounded-xl px-3 text-left text-sm font-semibold text-slate-800 hover:bg-slate-100"
          >
            <LogOutIcon className="size-4" />
            Sign out
          </button>
        </div>
      ) : null}
    </div>
  );
}
