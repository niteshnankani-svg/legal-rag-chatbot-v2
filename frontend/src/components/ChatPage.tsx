"use client";

import { useEffect, useRef, useState } from "react";
import { ApiError, askQuestionStream } from "@/lib/api";
import {
  assistantFromResponse,
  errorMessage,
  updateChat,
  useChatStore,
  type ChatMessage,
} from "@/lib/chat";
import { Composer } from "@/components/Composer";
import { HealthDot } from "@/components/HealthDot";
import { MessageList } from "@/components/MessageList";
import { SignIn } from "@/components/SignIn";
import { LOGIN_ON, signOut, useSession } from "@/lib/auth";

function questionLength(value: string): number {
  return [...value].length;
}

export function ChatPage() {
  const chat = useChatStore();
  const auth = useSession();
  const [draft, setDraft] = useState("");
  const [waiting, setWaiting] = useState(false);
  const [composerError, setComposerError] = useState<string | null>(null);
  const [liveMessage, setLiveMessage] = useState("");
  const [step, setStep] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const requestRef = useRef(0);

  useEffect(() => {
    if (!chat.ready) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    bottomRef.current?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "end" });
  }, [chat.ready, chat.messages, waiting]);

  function startNewConversation() {
    requestRef.current += 1;
    setWaiting(false);
    updateChat(() => ({ conversationId: null, messages: [] }));
    setComposerError(null);
    setLiveMessage("");
    setDraft("");
  }

  async function send(raw: string) {
    const question = raw.trim();
    const length = questionLength(question);
    if (length < 3) {
      setComposerError("Please enter at least 3 characters.");
      return;
    }
    if (length > 2000) {
      setComposerError("Please keep your question under 2000 characters.");
      return;
    }

    const requestId = requestRef.current + 1;
    requestRef.current = requestId;
    setComposerError(null);
    setDraft("");
    setLiveMessage("Searching the law...");
    setStep(null);
    const userMessage: ChatMessage = { id: crypto.randomUUID(), role: "user", text: question };
    updateChat((current) => ({
      conversationId: current.conversationId,
      messages: [...current.messages, userMessage],
    }));
    setWaiting(true);

    const stillCurrent = () => requestRef.current === requestId;
    const conversationAtSend = chat.conversationId;
    const onStep = (name: string) => {
      if (stillCurrent()) setStep(name);
    };

    try {
      let response;
      try {
        response = await askQuestionStream(question, onStep, conversationAtSend ?? undefined);
      } catch (error) {
        if (error instanceof ApiError && error.status === 404 && conversationAtSend && stillCurrent()) {
          updateChat((current) => ({ conversationId: null, messages: current.messages }));
          response = await askQuestionStream(question, onStep);
        } else {
          throw error;
        }
      }
      if (!stillCurrent()) return;
      const answer = assistantFromResponse(response);
      updateChat((current) => ({
        conversationId: response.conversation_id,
        messages: [...current.messages, answer],
      }));
      setLiveMessage(answer.text);
    } catch (error) {
      if (!stillCurrent()) return;
      const text =
        error instanceof ApiError
          ? error.message
          : "Something went wrong while searching the law. Please try again.";
      updateChat((current) => ({
        conversationId: current.conversationId,
        messages: [...current.messages, errorMessage(text)],
      }));
      setLiveMessage(text);
    } finally {
      if (stillCurrent()) setWaiting(false);
    }
  }

  if (LOGIN_ON && !auth.ready) {
    return <p className="p-6 text-slate-600">Loading...</p>;
  }
  if (LOGIN_ON && !auth.session) return <SignIn />;

  return (
    <div className="flex h-dvh flex-col bg-[#f4f7fb] text-slate-900">
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white">
        <div className="mx-auto flex w-full max-w-3xl flex-wrap items-center gap-3 px-4 py-3">
          <h1 className="min-w-0 flex-1 basis-full text-base font-semibold leading-snug text-slate-900 sm:basis-auto sm:text-lg">
            Legal RAG — Indian Criminal Law & Data Protection
          </h1>
          <div className="ml-auto flex items-center gap-3">
            <HealthDot />
            <button
              type="button"
              className="inline-flex min-h-11 items-center justify-center rounded-full border border-slate-300 bg-white px-4 text-sm font-semibold text-[#1e3a8a] hover:bg-slate-50"
              onClick={startNewConversation}
            >
              New conversation
            </button>
            {LOGIN_ON ? (
              <button
                type="button"
                className="inline-flex min-h-11 items-center justify-center rounded-full px-3 text-sm font-semibold text-slate-600 hover:bg-slate-50"
                onClick={() => {
                  startNewConversation();
                  void signOut();
                }}
              >
                Sign out
              </button>
            ) : null}
          </div>
        </div>
        <div className="h-1 bg-[#1e3a8a]" aria-hidden="true" />
      </header>

      <main className="min-h-0 flex-1 overflow-y-auto" aria-busy={waiting}>
        <div className="mx-auto w-full max-w-3xl px-4 py-6">
          {chat.ready ? (
            <MessageList
              messages={chat.messages}
              waiting={waiting}
              step={step}
              onExample={(question) => void send(question)}
            />
          ) : (
            <p className="sr-only">Loading conversation</p>
          )}
          <div ref={bottomRef} />
        </div>
      </main>

      <p className="sr-only" role="status" aria-live="polite">
        {liveMessage}
      </p>

      <Composer
        value={draft}
        waiting={waiting}
        error={composerError}
        onChange={(value) => {
          setDraft(value);
          if (composerError) setComposerError(null);
        }}
        onSubmit={() => void send(draft)}
      />
    </div>
  );
}
