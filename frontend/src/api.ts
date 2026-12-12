const base = "/api/v1/browser";
let csrf: string | null = null;

export class ApiError extends Error {
  constructor(public status: number) {
    super(
      status === 429
        ? "Too many requests. Please try again shortly."
        : status === 401
          ? "Sign-in required or credential invalid."
          : status === 422
            ? "Check your input and try again."
            : "The service is unavailable right now. Please try again.",
    );
  }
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
  if (!response.ok) throw new ApiError(response.status);
  if (path === "/staff/session") csrf = response.headers.get("X-CSRF-Token");
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export interface ChatHistoryTurn {
  role: "user" | "assistant";
  content: string;
}

export interface ChatResponse {
  answer: string;
  status: "answered" | "abstained";
  retrieval_status: string;
  verification_decision: string;
  correction_attempted: boolean;
  intent?: string | null;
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
