"use client";

import { useState } from "react";
import { signInWithGoogle } from "@/lib/auth";

export function SignIn() {
  const [busy, setBusy] = useState(false);

  return (
    <div className="flex h-dvh items-center justify-center bg-[#f4f7fb] px-4 text-slate-900">
      <section className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <h1 className="text-xl font-semibold">Legal RAG — Indian Criminal Law & Data Protection</h1>
        <p className="mt-3 text-base leading-relaxed text-slate-600">
          This is a private beta. Sign in with the Google account you were invited with.
        </p>
        <button
          type="button"
          disabled={busy}
          className="mt-6 inline-flex min-h-11 w-full items-center justify-center rounded-full bg-[#1e3a8a] px-4 text-base font-semibold text-white hover:bg-[#1e40af] disabled:opacity-60"
          onClick={() => {
            setBusy(true);
            void signInWithGoogle().catch(() => setBusy(false));
          }}
        >
          {busy ? "Opening Google..." : "Sign in with Google"}
        </button>
        <p className="mt-6 text-sm text-slate-600">Legal information, not legal advice.</p>
      </section>
    </div>
  );
}
