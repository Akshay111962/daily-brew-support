const base = "/api/v1/browser";
let csrf: string | null = null;

export class ApiError extends Error {
  constructor(
    public status: number,
    public retryAfter?: number,
    detail?: string,
  ) {
    super(
      detail ??
        (status === 429
          ? "Too many requests. Please try again shortly."
          : status === 401
            ? "Sign-in required or credential invalid."
            : status === 422
              ? "Check your input and try again."
              : "The service is unavailable right now. The demo may be waking up. Please try again."),
    );
  }
}

function retrySeconds(value: unknown): number | undefined {
  const seconds =
    typeof value === "string" && /^\d+$/.test(value) ? Number(value) : value;
  return typeof seconds === "number" &&
    Number.isSafeInteger(seconds) &&
    seconds > 0
    ? seconds
    : undefined;
}

export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const response = await fetch(base + path, {
    method,
    signal,
    credentials: "same-origin",
    cache: "no-store",
    headers: {
      "X-Daily-Brew-Browser": "1",
      ...(path.startsWith("/staff/") && method !== "GET" && csrf
        ? { "X-CSRF-Token": csrf }
        : {}),
      ...(body === undefined ? {} : { "Content-Type": "application/json" }),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (path.startsWith("/staff/") && response.status === 401) csrf = null;
  if (!response.ok)
    throw new ApiError(
      response.status,
      retrySeconds(response.headers.get("Retry-After")),
    );
  if (path === "/staff/session") csrf = response.headers.get("X-CSRF-Token");
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export interface ChatHistoryTurn {
  role: "user" | "assistant";
  content: string;
}

export interface ProductCard {
  id: string;
  sku: string;
  name: string;
  size: string;
  price_inr: number;
  availability: string;
  stock_quantity: number;
  rating: number;
}

export interface OutletCard {
  outlet_id: string;
  name: string;
  city: string;
  locality: string;
  opening_hours: string;
  demo_address: string;
  outlet_status: string;
}

export interface ChatResponse {
  answer: string;
  status: "answered" | "abstained";
  retrieval_status: string;
  verification_decision: string;
  correction_attempted: boolean;
  intent?: string | null;
  execution_route?: string | null;
  memory_status?: string | null;
  products?: ProductCard[];
  outlets?: OutletCard[];
  suggested_followups?: string[];
}

export interface ChatSessionResponse {
  conversation_id?: string | null;
  memory_status: string;
  messages: {
    role: "user" | "assistant";
    content: string;
    intent?: string | null;
    timestamp?: string;
  }[];
  active_product?: string | null;
  preferred_outlet?: string | null;
  preferred_coffee?: string | null;
  budget_inr?: number | null;
}

export async function sendChatWithStream(
  body: { question: string; history?: ChatHistoryTurn[] },
  onDelta: (partial: string) => void,
  signal?: AbortSignal,
): Promise<ChatResponse> {
  const response = await fetch(base + "/chat", {
    method: "POST",
    signal,
    credentials: "same-origin",
    cache: "no-store",
    headers: {
      "X-Daily-Brew-Browser": "1",
      "Content-Type": "application/json",
      Accept: "text/event-stream, application/json",
    },
    body: JSON.stringify(body),
  });
  if (!response.ok)
    throw new ApiError(
      response.status,
      retrySeconds(response.headers.get("Retry-After")),
    );
  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.includes("text/event-stream") || !response.body) {
    return (await response.json()) as ChatResponse;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let accumulated = "";
  let finalResponse: ChatResponse | null = null;
  let currentEvent = "message";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split(/\r?\n/);
    buffer = lines.pop() ?? "";
    for (const rawLine of lines) {
      const line = rawLine.trimEnd();
      if (!line) {
        currentEvent = "message";
        continue;
      }
      if (line.startsWith("event:")) {
        currentEvent = line.slice(6).trim();
        continue;
      }
      if (line.startsWith("data:")) {
        const dataStr = line.slice(5).trim();
        if (!dataStr) continue;
        const parsed = JSON.parse(dataStr) as Record<string, unknown>;
        if (currentEvent === "delta" && typeof parsed.content === "string") {
          accumulated += parsed.content;
          onDelta(accumulated);
        } else if (currentEvent === "done") {
          finalResponse = parsed as unknown as ChatResponse;
        } else if (currentEvent === "error") {
          await reader.cancel();
          throw new ApiError(
            typeof parsed.status === "number" ? parsed.status : 502,
            retrySeconds(parsed.retry_after_seconds),
            typeof parsed.detail === "string" ? parsed.detail : undefined,
          );
        }
      }
    }
  }

  if (finalResponse) return finalResponse;
  throw new ApiError(502);
}

export interface Order {
  order_id: string;
  customer_name: string;
  customer_phone: string;
  status: string;
  courier: string | null;
  awb: string | null;
  items: string;
  pincode: string;
  created_at: string;
  shipped_at: string | null;
  total: number;
}
export interface SearchResult {
  orders: Order[];
  total_orders: number;
}
export interface Draft {
  draft_text: string;
  sent: false;
}
export interface Ticket {
  ticket: {
    ticket_id: string;
    customer_phone: string;
    message: string;
    channel: string;
    created_at: string;
  };
  latest_order: Order | null;
  current_order_status: string | null;
  suggested_reply: string;
  saved_draft: Draft | null;
}
export interface Queue {
  total_open_tickets: number;
  tickets: Ticket[];
}
export interface Flags {
  delayed_shipment_count: number;
  multiple_open_ticket_customer_count: number;
  delayed_shipments: {
    order_id: string;
    customer_name: string;
    days_since_shipment: number;
    awb: string | null;
  }[];
  multiple_open_ticket_customers: {
    customer_phone: string;
    customer_name: string | null;
    open_ticket_count: number;
  }[];
}
