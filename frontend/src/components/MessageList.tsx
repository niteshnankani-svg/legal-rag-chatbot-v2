import { ArrowRightIcon, LockIcon, MessageIcon, ScaleIcon, ShieldIcon } from "@/components/Icons";
import { MessageBubble } from "@/components/MessageBubble";
import { ProgressChecklist } from "@/components/ProgressChecklist";
import type { ChatMessage } from "@/lib/chat";

export const EXAMPLE_QUESTIONS = [
  "What is the punishment for cheating?",
  "Police refused to register my FIR. What can I do?",
  "Kya FIR WhatsApp se ho sakti hai?",
  "Can an app keep my data after I delete my account?",
] as const;

const EXAMPLE_ICONS = [ScaleIcon, ShieldIcon, MessageIcon, LockIcon];

const ACTS = ["BNS", "BNSS", "BSA", "DPDP Act 2023"];

type MessageListProps = {
  messages: ChatMessage[];
  waiting: boolean;
  step: string | null;
  onExample: (question: string) => void;
};

export function MessageList({ messages, waiting, step, onExample }: MessageListProps) {
  if (messages.length === 0 && !waiting) {
    return (
      <section aria-labelledby="empty-heading" className="mx-auto max-w-2xl pt-4 sm:pt-12">
        <p className="animate-rise text-xs font-semibold tracking-[0.16em] text-saffron-ink uppercase">
          Indian criminal law &amp; data protection
        </p>
        <h2
          id="empty-heading"
          className="animate-rise mt-2 font-serif text-4xl leading-[1.1] font-semibold tracking-tight text-navy sm:text-5xl"
          style={{ animationDelay: "60ms" }}
        >
          Ask about the law
        </h2>
        <p
          className="animate-rise mt-4 max-w-xl text-lg leading-relaxed text-slate-700"
          style={{ animationDelay: "120ms" }}
        >
          Questions on the BNS, BNSS, BSA, and the DPDP Act 2023. Answers cite the section
          they come from.
        </p>

        <ul
          className="animate-rise mt-5 flex flex-wrap gap-2"
          style={{ animationDelay: "160ms" }}
          aria-label="Laws covered"
        >
          {ACTS.map((act) => (
            <li
              key={act}
              className="rounded-full border border-slate-300 bg-white px-3 py-1 text-sm font-semibold text-slate-800"
            >
              {act}
            </li>
          ))}
        </ul>

        <h3 className="animate-rise mt-9 text-sm font-semibold tracking-wide text-slate-700 uppercase"
          style={{ animationDelay: "200ms" }}>
          Try asking
        </h3>
        <ul className="mt-3 grid gap-3 sm:grid-cols-2">
          {EXAMPLE_QUESTIONS.map((question, index) => {
            const Icon = EXAMPLE_ICONS[index] ?? ScaleIcon;
            return (
              <li
                key={question}
                className="animate-rise"
                style={{ animationDelay: `${240 + index * 70}ms` }}
              >
                <button
                  type="button"
                  className="group card-shadow flex h-full min-h-24 w-full cursor-pointer items-start gap-3 rounded-2xl border border-slate-200 bg-white p-4 text-left text-base leading-relaxed text-slate-900 transition hover:-translate-y-0.5 hover:border-brand"
                  onClick={() => onExample(question)}
                >
                  <span className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-brand transition-colors group-hover:bg-brand group-hover:text-white">
                    <Icon className="size-5" />
                  </span>
                  <span className="flex-1">{question}</span>
                  <ArrowRightIcon className="mt-1.5 size-4 shrink-0 text-slate-500 transition-transform group-hover:translate-x-0.5 group-hover:text-brand" />
                </button>
              </li>
            );
          })}
        </ul>
        <p className="mt-8 text-sm text-slate-700">Legal information, not legal advice.</p>
      </section>
    );
  }

  return (
    <div className="space-y-5">
      <h2 className="sr-only">Conversation</h2>
      <ol className="space-y-5">
        {messages.map((message) => (
          <li key={message.id}>
            <MessageBubble message={message} />
          </li>
        ))}
      </ol>
      {waiting ? <ProgressChecklist step={step} /> : null}
    </div>
  );
}
