export type SourceReason = "search" | "cross_ref" | "schedule";

export type Source = {
  id: string;
  title: string;
  reason: SourceReason;
};

export type CacheStatus = "answer" | "search" | null;

export type AskRequest = {
  question: string;
  conversation_id?: string;
};

export type AskResponse = {
  conversation_id: string;
  answer: string;
  cited: string[];
  sources: Source[];
  cache: CacheStatus;
  timings_ms: Record<string, number>;
  note: string;
};

export type HealthResponse = {
  status: string;
  data_run?: number;
  models?: string;
};

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

const DEFAULT_NOTE = "Legal information, not legal advice.";

function apiBase(): string {
  const url = process.env.NEXT_PUBLIC_API_URL;
  if (!url) {
    throw new ApiError(
      "This app is not connected to the API. Set NEXT_PUBLIC_API_URL and restart.",
      0,
    );
  }
  return url.replace(/\/$/, "");
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

async function readJson(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text) return null;
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return null;
  }
}

function messageFromDetail(detail: unknown): string {
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail)) {
    const messages = detail.flatMap((item) => {
      if (isRecord(item) && typeof item.msg === "string" && item.msg.trim()) {
        return [item.msg];
      }
      return [];
    });
    if (messages.length > 0) return messages.join(" ");
  }
  return "That question should be between 3 and 2000 characters.";
}

function parseReason(value: unknown): SourceReason | null {
  if (value === "search" || value === "cross_ref" || value === "schedule") {
    return value;
  }
  return null;
}

function parseAskResponse(value: unknown): AskResponse {
  if (!isRecord(value)) {
    throw new ApiError("The server returned an unexpected response. Please try again.", 500);
  }
  if (typeof value.conversation_id !== "string" || typeof value.answer !== "string") {
    throw new ApiError("The server returned an unexpected response. Please try again.", 500);
  }
  if (!Array.isArray(value.cited) || !value.cited.every((id) => typeof id === "string")) {
    throw new ApiError("The server returned an unexpected response. Please try again.", 500);
  }
  if (!Array.isArray(value.sources)) {
    throw new ApiError("The server returned an unexpected response. Please try again.", 500);
  }

  const sources: Source[] = [];
  for (const item of value.sources) {
    if (!isRecord(item) || typeof item.id !== "string" || typeof item.title !== "string") {
      throw new ApiError("The server returned an unexpected response. Please try again.", 500);
    }
    const reason = parseReason(item.reason);
    if (!reason) {
      throw new ApiError("The server returned an unexpected response. Please try again.", 500);
    }
    sources.push({ id: item.id, title: item.title, reason });
  }

  const cache: CacheStatus =
    value.cache === "answer" || value.cache === "search" || value.cache === null
      ? value.cache
      : null;

  const timings_ms: Record<string, number> = {};
  if (isRecord(value.timings_ms)) {
    for (const [step, ms] of Object.entries(value.timings_ms)) {
      if (typeof ms === "number" && Number.isFinite(ms)) timings_ms[step] = ms;
    }
  }

  const note = typeof value.note === "string" && value.note.trim() ? value.note : DEFAULT_NOTE;

  return {
    conversation_id: value.conversation_id,
    answer: value.answer,
    cited: value.cited,
    sources,
    cache,
    timings_ms,
    note,
  };
}

export async function askQuestion(
  question: string,
  conversationId?: string,
  signal?: AbortSignal,
): Promise<AskResponse> {
  const body: AskRequest = { question };
  if (conversationId) body.conversation_id = conversationId;

  let response: Response;
  try {
    response = await fetch(`${apiBase()}/ask`, {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body),
      signal,
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError("The server could not be reached. Please try again.", 0);
  }

  if (response.status === 422) {
    const payload = await readJson(response);
    const detail = isRecord(payload) ? payload.detail : undefined;
    throw new ApiError(messageFromDetail(detail), 422);
  }

  if (response.status === 404) {
    throw new ApiError("That conversation could not be found.", 404);
  }

  if (!response.ok) {
    throw new ApiError("Something went wrong while searching the law. Please try again.", response.status);
  }

  return parseAskResponse(await readJson(response));
}

export async function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  let response: Response;
  try {
    response = await fetch(`${apiBase()}/health`, {
      method: "GET",
      headers: { Accept: "application/json" },
      cache: "no-store",
      signal,
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError("The server could not be reached.", 0);
  }

  if (!response.ok) {
    throw new ApiError("The server is not available.", response.status);
  }

  const payload = await readJson(response);
  if (!isRecord(payload) || payload.status !== "ok") {
    throw new ApiError("The server is not available.", response.status);
  }

  return {
    status: "ok",
    data_run: typeof payload.data_run === "number" ? payload.data_run : undefined,
    models: typeof payload.models === "string" ? payload.models : undefined,
  };
}
