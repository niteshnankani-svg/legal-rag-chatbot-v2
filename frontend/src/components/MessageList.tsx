import { MessageBubble } from "@/components/MessageBubble";
import type { ChatMessage } from "@/lib/chat";

export const EXAMPLE_QUESTIONS = [
  "What is the punishment for cheating?",
  "Police refused to register my FIR. What can I do?",
  "Kya FIR WhatsApp se ho sakti hai?",
  "Can an app keep my data after I delete my account?",
] as const;

type MessageListProps = {
  messages: ChatMessage[];
  waiting: boolean;
  onExample: (question: string) => void;
};

export function MessageList({ messages, waiting, onExample }: MessageListProps) {
  if (messages.length === 0 && !waiting) {
    return (
      <section aria-labelledby="empty-heading" className="mx-auto max-w-2xl pt-6 sm:pt-12">
        <h2 id="empty-heading" className="text-2xl font-semibold tracking-tight text-slate-900">
          Ask about the law
        </h2>
        <p className="mt-2 max-w-xl text-base leading-relaxed text-slate-600">
          Questions on the BNS, BNSS, BSA, and the DPDP Act 2023. Answers cite the section
          they come from.
        </p>
        <ul className="mt-6 grid gap-3 sm:grid-cols-2">
          {EXAMPLE_QUESTIONS.map((question) => (
            <li key={question}>
              <button
                type="button"
                className="h-full w-full rounded-2xl border border-slate-200 bg-white p-4 text-left text-base leading-relaxed text-slate-900 shadow-sm hover:border-[#1e3a8a]"
                onClick={() => onExample(question)}
              >
                {question}
              </button>
            </li>
          ))}
        </ul>
        <p className="mt-6 text-sm text-slate-600">Legal information, not legal advice.</p>
      </section>
    );
  }

  return (
    <div className="space-y-4">
      <h2 className="sr-only">Conversation</h2>
      <ol className="space-y-4">
        {messages.map((message) => (
          <li key={message.id}>
            <MessageBubble message={message} />
          </li>
        ))}
      </ol>
      {waiting ? (
        <p
          role="status"
          className="inline-flex items-center gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-base text-slate-700 shadow-sm"
        >
          <span className="inline-flex gap-1" aria-hidden="true">
            <span className="typing-dot size-1.5 rounded-full bg-[#1e3a8a]" />
            <span className="typing-dot size-1.5 rounded-full bg-[#1e3a8a] [animation-delay:150ms]" />
            <span className="typing-dot size-1.5 rounded-full bg-[#1e3a8a] [animation-delay:300ms]" />
          </span>
          Searching the law...
        </p>
      ) : null}
    </div>
  );
}
