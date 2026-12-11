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
import { AccountMenu } from "@/components/AccountMenu";
import { Composer } from "@/components/Composer";
import { HealthDot } from "@/components/HealthDot";
import { PlusIcon, ScaleIcon } from "@/components/Icons";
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
  const mainRef = useRef<HTMLElement>(null);
  const requestRef = useRef(0);

  useEffect(() => {
    if (!chat.ready) return;
    if (chat.messages.length === 0 && !waiting) {
      // The welcome screen starts at its top, not at the bottom.
      mainRef.current?.scrollTo({ top: 0 });
      return;
    }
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
    return (
      <div className="flex h-dvh items-center justify-center gap-3 bg-paper text-slate-700">
        <span className="flex size-10 items-center justify-center rounded-xl bg-navy text-saffron-light">
          <ScaleIcon className="size-5" />
        </span>
        <p>Loading...</p>
      </div>
    );
  }
  if (LOGIN_ON && !auth.session) return <SignIn />;

  return (
    <div className="flex h-dvh flex-col bg-paper text-slate-900">
      <header className="on-dark sticky top-0 z-20 bg-navy text-white">
        <div className="mx-auto flex w-full max-w-3xl items-center gap-3 px-4 py-2">
          <span
            aria-hidden="true"
            className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-white/10 text-saffron-light ring-1 ring-white/15"
          >
            <ScaleIcon className="size-5" />
          </span>
          <h1 className="min-w-0 flex-1 leading-tight">
            <span className="block font-serif text-xl font-semibold tracking-tight">
              Legal RAG
            </span>
            <span className="block text-xs text-slate-300 max-sm:sr-only">
              <span className="sr-only">— </span>Indian Criminal Law &amp; Data Protection
            </span>
          </h1>
          <HealthDot />
          <button
            type="button"
            className="inline-flex min-h-11 min-w-11 cursor-pointer items-center justify-center gap-1.5 rounded-full border border-white/25 px-3 text-sm font-semibold text-white hover:bg-white/10"
            onClick={startNewConversation}
          >
            <PlusIcon className="size-4" />
            <span className="max-sm:sr-only">New conversation</span>
          </button>
          {LOGIN_ON ? (
            <AccountMenu
              session={auth.session}
              onSignOut={() => {
                startNewConversation();
                void signOut();
              }}
            />
          ) : null}
        </div>
        <div
          className="h-0.5 bg-gradient-to-r from-transparent via-saffron to-transparent"
          aria-hidden="true"
        />
      </header>

      <main ref={mainRef} className="min-h-0 flex-1 overflow-y-auto" aria-busy={waiting}>
        <div className="mx-auto w-full max-w-3xl px-4 py-6 sm:py-8">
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
