import { MessageBubble } from "@/components/MessageBubble";
import type { ChatMessage } from "@/lib/chat";

export const EXAMPLE_QUESTIONS = [
  "What is the punishment for cheating?",
  "Police refused to register my FIR. What can I do?",
  "Kya FIR WhatsApp se ho sakti hai?",
  "Can an app keep my data after I delete my account?",
] as const;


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


type MessageListProps = {
  messages: ChatMessage[];
  waiting: boolean;
  step: string | null;
  onExample: (question: string) => void;
};

export function MessageList({ messages, waiting, step, onExample }: MessageListProps) {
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
        <div role="status" className="rounded-2xl border border-slate-200 bg-white px-4 py-3 text-base shadow-sm">
          <ol className="space-y-2">
            {STEPS.map((box, i) => {
              const ticked = boxesTicked(step);
              const done = i < ticked;
              const now = i === ticked;
              return (
                <li key={box.after}
                  className={done ? "text-slate-500" : now ? "font-semibold text-slate-900" : "text-slate-400"}>
                  <span aria-hidden="true" className="mr-2 inline-block w-5">
                    {done ? "✓" : now ? "⏳" : "·"}
                  </span>
                  {box.label}
                </li>
              );
            })}
          </ol>
        </div>
      ) : null}
    </div>
  );
}
