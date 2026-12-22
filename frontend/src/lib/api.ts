import type { Cart, ChatEvent, Order, Preview, Profile } from "./types";

const TOKEN_KEY = "twiggy.token";

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string | null) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* storage unavailable: session lasts until reload */
  }
}

export class ApiError extends Error {
  code: string;
  status: number;
  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("content-type")) headers.set("content-type", "application/json");
  const token = getToken();
  if (token) headers.set("authorization", `Bearer ${token}`);
  const res = await fetch(path, { ...init, headers });
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof body.detail === "string" ? body.detail : Array.isArray(body.detail) ? body.detail[0]?.msg : undefined;
    throw new ApiError(res.status, body.error ?? "ERROR", body.message ?? detail ?? res.statusText);
  }
  return body as T;
}

export const post = <T,>(path: string, body?: unknown) =>
  api<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

async function* readSSE(res: Response): AsyncGenerator<{ event: string; data: string }> {
  const reader = res.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let idx;
    while ((idx = buffer.indexOf("\n\n")) >= 0) {
      const raw = buffer.slice(0, idx);
      buffer = buffer.slice(idx + 2);
      let event = "message";
      const data: string[] = [];
      for (const line of raw.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
      }
      if (data.length) yield { event, data: data.join("\n") };
    }
  }
}

export async function* streamChat(message: string, conversationId: string | null, signal?: AbortSignal): AsyncGenerator<ChatEvent> {
  const res = await fetch("/api/chat", {
    method: "POST",
    headers: { "content-type": "application/json", authorization: `Bearer ${getToken()}` },
    body: JSON.stringify({ message, conversation_id: conversationId }),
    signal,
  });
  if (!res.ok || !res.body) throw new ApiError(res.status, "CHAT_FAILED", "Genie is unavailable right now.");
  for await (const { data } of readSSE(res)) {
    yield JSON.parse(data) as ChatEvent;
  }
}

export type LiveEvent = { type: "cart"; data: Cart } | { type: "order"; data: Order };

/** Live cart/order updates for the signed-in user. Reconnects with backoff until stopped. */
export function subscribeLive(onEvent: (e: LiveEvent) => void): () => void {
  const controller = new AbortController();
  let delay = 1000;
  (async () => {
    while (!controller.signal.aborted) {
      try {
        const res = await fetch("/api/events", {
          headers: { authorization: `Bearer ${getToken()}` },
          signal: controller.signal,
        });
        if (res.status === 401) return;
        if (!res.ok || !res.body) throw new Error("events stream failed");
        delay = 1000;
        for await (const { event, data } of readSSE(res)) {
          if (event === "cart" || event === "order") onEvent({ type: event, data: JSON.parse(data) } as LiveEvent);
        }
      } catch {
        if (controller.signal.aborted) return;
      }
      await new Promise((r) => setTimeout(r, delay));
      delay = Math.min(delay * 2, 15000);
    }
  })();
  return () => controller.abort();
}

export const fetchProfile = () => api<Profile>("/api/me");
export const fetchCart = () => api<Cart>("/api/cart");
export const previewOrder = () => post<Preview>("/api/orders/preview");
export const placeOrder = (confirmation_id: string, confirm_total?: number) =>
  post<Order>("/api/orders", { confirmation_id, confirm_total });
