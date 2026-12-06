import { useSyncExternalStore } from "react";
import type { AskResponse, CacheStatus, Source, SourceReason } from "@/lib/api";

export type UserMessage = {
  id: string;
  role: "user";
  text: string;
};

export type AssistantMessage = {
  id: string;
  role: "assistant";
  text: string;
  cited: string[];
  sources: Source[];
  cache: CacheStatus;
  timingsMs: Record<string, number>;
  note: string;
  isError: boolean;
};

export type ChatMessage = UserMessage | AssistantMessage;

export type StoredChat = {
  version: 1;
  conversationId: string | null;
  messages: ChatMessage[];
};

const STORAGE_KEY = "legal-rag-v2-chat";
const UUID =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isReason(value: unknown): value is SourceReason {
  return value === "search" || value === "cross_ref" || value === "schedule";
}

function isSource(value: unknown): value is Source {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.title === "string" &&
    isReason(value.reason)
  );
}

function isCache(value: unknown): value is CacheStatus {
  return value === "answer" || value === "search" || value === null;
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === "string");
}

function isTimings(value: unknown): value is Record<string, number> {
  if (!isRecord(value)) return false;
  return Object.values(value).every((item) => typeof item === "number" && Number.isFinite(item));
}

function isMessage(value: unknown): value is ChatMessage {
  if (!isRecord(value) || typeof value.id !== "string" || typeof value.text !== "string") {
    return false;
  }
  if (value.role === "user") return true;
  if (value.role !== "assistant") return false;
  return (
    isStringArray(value.cited) &&
    Array.isArray(value.sources) &&
    value.sources.every(isSource) &&
    isCache(value.cache) &&
    isTimings(value.timingsMs) &&
    typeof value.note === "string" &&
    typeof value.isError === "boolean"
  );
}

export function loadChat(): StoredChat | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed: unknown = JSON.parse(raw);
    if (!isRecord(parsed) || parsed.version !== 1 || !Array.isArray(parsed.messages)) {
      return null;
    }
    if (!parsed.messages.every(isMessage)) return null;
    const conversationId =
      typeof parsed.conversationId === "string" && UUID.test(parsed.conversationId)
        ? parsed.conversationId
        : null;
    return { version: 1, conversationId, messages: parsed.messages };
  } catch {
    return null;
  }
}

export function saveChat(conversationId: string | null, messages: ChatMessage[]): void {
  const stored: StoredChat = { version: 1, conversationId, messages };
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(stored));
  } catch {
    // A full or blocked store should not stop the conversation on screen.
  }
}

export function clearChat(): void {
  try {
    window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    // Ignore storage failures; in-memory state is already cleared.
  }
}

export type ChatSnapshot = {
  ready: boolean;
  conversationId: string | null;
  messages: ChatMessage[];
};

const SERVER_SNAPSHOT: ChatSnapshot = {
  ready: false,
  conversationId: null,
  messages: [],
};

let clientSnapshot: ChatSnapshot | null = null;
const listeners = new Set<() => void>();

function emit(): void {
  for (const listener of listeners) listener();
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function getClientSnapshot(): ChatSnapshot {
  if (!clientSnapshot) {
    const stored = loadChat();
    clientSnapshot = {
      ready: true,
      conversationId: stored?.conversationId ?? null,
      messages: stored?.messages ?? [],
    };
  }
  return clientSnapshot;
}

export function useChatStore(): ChatSnapshot {
  return useSyncExternalStore(subscribe, getClientSnapshot, () => SERVER_SNAPSHOT);
}

export function updateChat(
  updater: (current: ChatSnapshot) => Pick<ChatSnapshot, "conversationId" | "messages">,
): void {
  const current = getClientSnapshot();
  const next = updater(current);
  clientSnapshot = { ready: true, ...next };
  if (next.messages.length === 0 && next.conversationId === null) clearChat();
  else saveChat(next.conversationId, next.messages);
  emit();
}

export function assistantFromResponse(response: AskResponse): AssistantMessage {
  return {
    id: crypto.randomUUID(),
    role: "assistant",
    text: response.answer,
    cited: response.cited,
    sources: response.sources,
    cache: response.cache,
    timingsMs: response.timings_ms,
    note: response.note,
    isError: false,
  };
}

export function errorMessage(text: string): AssistantMessage {
  return {
    id: crypto.randomUUID(),
    role: "assistant",
    text,
    cited: [],
    sources: [],
    cache: null,
    timingsMs: {},
    note: "",
    isError: true,
  };
}

export function orderSources(sources: Source[], cited: string[]): Source[] {
  const citedOrder = new Map(cited.map((id, index) => [id, index]));
  return sources
    .map((source, index) => ({ source, index }))
    .sort((a, b) => {
      const aRank = citedOrder.has(a.source.id) ? 0 : 1;
      const bRank = citedOrder.has(b.source.id) ? 0 : 1;
      if (aRank !== bRank) return aRank - bRank;
      if (aRank === 0) {
        return (citedOrder.get(a.source.id) ?? 0) - (citedOrder.get(b.source.id) ?? 0);
      }
      return a.index - b.index;
    })
    .map(({ source }) => source);
}
