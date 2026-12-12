"use client";

import Link from "next/link";
import { useState } from "react";
import { GoogleIcon, ScaleIcon, ShieldIcon } from "@/components/Icons";
import { signInWithGoogle } from "@/lib/auth";

const ACTS = [
  { short: "BNS", full: "Bharatiya Nyaya Sanhita", about: "Offences and their punishments" },
  {
    short: "BNSS",
    full: "Bharatiya Nagarik Suraksha Sanhita",
    about: "FIRs, police powers, bail and trial",
  },
  { short: "BSA", full: "Bharatiya Sakshya Adhiniyam", about: "What counts as evidence in court" },
  {
    short: "DPDP Act 2023",
    full: "Digital Personal Data Protection Act",
    about: "Your rights over your personal data",
  },
];

export function SignIn() {
  const [busy, setBusy] = useState(false);

  return (
    <main className="grid min-h-dvh bg-paper text-slate-900 lg:grid-cols-2 lg:grid-rows-[auto_1fr]">
      {/* One continuous navy backdrop behind the left column on wide screens. */}
      <div
        aria-hidden="true"
        className="hero-bg hidden lg:col-start-1 lg:row-span-2 lg:row-start-1 lg:block"
      />
      <section className="hero-bg on-dark px-6 pt-10 pb-20 text-white sm:px-10 lg:bg-transparent lg:bg-none lg:col-start-1 lg:row-start-1 lg:px-14 lg:pt-16 lg:pb-8">
        <div className="mx-auto max-w-xl lg:mx-0 lg:ml-auto">
          <div className="animate-rise flex items-center gap-3">
            <span
              aria-hidden="true"
              className="flex size-11 items-center justify-center rounded-xl bg-white/10 text-saffron-light ring-1 ring-white/20"
            >
              <ScaleIcon className="size-6" />
            </span>
            <p className="text-xs font-semibold tracking-[0.16em] text-saffron-light uppercase">
              Beta
            </p>
          </div>
          <h1
            className="animate-rise mt-8 font-serif text-5xl leading-[1.05] font-semibold tracking-tight sm:text-6xl"
            style={{ animationDelay: "60ms" }}
          >
            Nyay.ly
            <span className="sr-only"> — </span>
            <span className="mt-3 block font-sans text-lg font-medium tracking-normal text-slate-200 sm:text-xl">
              Indian Criminal Law &amp; Data Protection
            </span>
          </h1>
          <p
            className="animate-rise mt-6 max-w-md text-lg leading-relaxed text-slate-200"
            style={{ animationDelay: "120ms" }}
          >
            Ask in plain English, Hindi or Hinglish. Get a clear answer that points to the exact
            section it comes from.
          </p>
        </div>
      </section>

      <section
        className="relative z-10 -mt-12 px-4 sm:px-10 lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:mt-0 lg:flex lg:items-center lg:justify-center lg:px-14"
        aria-label="Sign in"
      >
        <div
          className="animate-rise card-shadow mx-auto w-full max-w-md rounded-3xl border border-slate-200 bg-white p-7 sm:p-9"
          style={{ animationDelay: "160ms" }}
        >
          <p className="inline-flex items-center gap-2 rounded-full bg-saffron-soft px-3 py-1 text-xs font-semibold tracking-wide text-saffron-ink uppercase">
            Free beta
          </p>
          <h2 className="mt-4 font-serif text-3xl font-semibold tracking-tight text-navy">
            Welcome
          </h2>
          <p className="mt-3 text-base leading-relaxed text-slate-700">
            Sign in with your Google account to start asking. It's free during the beta.
          </p>
          <button
            type="button"
            disabled={busy}
            className="mt-7 inline-flex min-h-12 w-full cursor-pointer items-center justify-center gap-3 rounded-full border border-slate-300 bg-white px-5 text-base font-semibold text-slate-900 shadow-sm transition hover:border-brand hover:shadow disabled:cursor-wait disabled:opacity-70"
            onClick={() => {
              setBusy(true);
              void signInWithGoogle().catch(() => setBusy(false));
            }}
          >
            <GoogleIcon className="size-5" />
            {busy ? "Opening Google..." : "Sign in with Google"}
          </button>
          <p className="mt-6 flex items-start gap-2 text-sm leading-relaxed text-slate-700">
            <ShieldIcon className="mt-0.5 size-4 shrink-0 text-brand" />
            <span>Legal information, not legal advice.</span>
          </p>
          <p className="mt-3 text-sm leading-relaxed text-slate-600">
            By signing in you agree to how we handle your data, explained in our{" "}
            <Link href="/privacy" className="font-semibold text-brand underline underline-offset-2">
              privacy notice
            </Link>
            .
          </p>
        </div>
      </section>

      <section
        aria-labelledby="acts-heading"
        className="px-4 pt-10 pb-12 sm:px-10 lg:col-start-1 lg:row-start-2 lg:px-14 lg:pt-0 lg:pb-16"
      >
        <div className="mx-auto max-w-xl lg:mx-0 lg:ml-auto">
          <h2
            id="acts-heading"
            className="text-sm font-semibold tracking-wide text-slate-700 uppercase lg:text-slate-300"
          >
            What it covers
          </h2>
          <ul className="mt-4 grid gap-3 sm:grid-cols-2">
            {ACTS.map((act, index) => (
              <li
                key={act.short}
                className="animate-rise rounded-2xl border border-slate-200 bg-white p-4 lg:border-white/15 lg:bg-white/5"
                style={{ animationDelay: `${220 + index * 60}ms` }}
              >
                <p className="font-serif text-xl font-semibold text-navy lg:text-white">
                  {act.short}
                </p>
                <p className="mt-0.5 text-sm font-medium text-slate-800 lg:text-slate-200">
                  {act.full}
                </p>
                <p className="mt-1 text-sm text-slate-700 lg:text-slate-300">{act.about}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>
    </main>
  );
}
