import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Privacy notice — Nyay.ly",
  description: "What Nyay.ly collects during the beta, why, and how to have it deleted.",
};

const SECTIONS: { heading: string; body: string[] }[] = [
  {
    heading: "What we collect",
    body: [
      "Your name and email address from Google, when you sign in.",
      "The questions you ask and the answers you get, with timing details (how long each step took).",
      "Phone numbers and Aadhaar-like numbers are masked in our analytics logs. Please still avoid typing them.",
    ],
  },
  {
    heading: "Why",
    body: [
      "To answer your questions and keep the conversation going.",
      "To check answer quality and speed, and to improve the service during the beta.",
      "We do not sell your data and we do not use it for advertising.",
    ],
  },
  {
    heading: "Who handles it",
    body: [
      "Our server and database run on Google Cloud in Mumbai, India.",
      "Sign-in is handled by Supabase with Google sign-in.",
      "To write an answer, your question and the relevant law sections are sent to Anthropic's Claude AI.",
    ],
  },
  {
    heading: "How long we keep it",
    body: [
      "For the length of the beta. When the beta ends, your questions and account details are deleted within 30 days.",
    ],
  },
  {
    heading: "Your choices",
    body: [
      "Please don't type sensitive personal details (for example health, bank or ID numbers) into your questions.",
      "To see or delete your data, or to withdraw consent, send a message to @nyay.ly on Instagram. We will act on it within 30 days.",
    ],
  },
];

export default function PrivacyPage() {
  return (
    <main className="mx-auto w-full max-w-2xl px-5 py-12 text-slate-800">
      <Link href="/" className="text-sm font-semibold text-brand underline underline-offset-2">
        ← Back to Nyay.ly
      </Link>
      <h1 className="mt-6 font-serif text-4xl font-semibold tracking-tight text-navy">
        Privacy notice
      </h1>
      <p className="mt-3 text-base leading-relaxed text-slate-600">
        Nyay.ly is a free beta that answers questions about India&apos;s new criminal laws and the
        Digital Personal Data Protection Act 2023. This notice explains, in plain words, what we
        collect and why.
      </p>
      {SECTIONS.map((section) => (
        <section key={section.heading} className="mt-8">
          <h2 className="font-serif text-2xl font-semibold text-navy">{section.heading}</h2>
          <ul className="mt-3 list-disc space-y-2 pl-5 text-base leading-relaxed">
            {section.body.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </section>
      ))}
      <p className="mt-10 text-sm text-slate-600">
        Legal information, not legal advice. Last updated: 12 December 2026.
      </p>
    </main>
  );
}
