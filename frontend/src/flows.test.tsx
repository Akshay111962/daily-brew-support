import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { Website } from "./Website";
import { Staff } from "./Staff";
import { sendChatWithStream } from "./api";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("a stream without a final event rejects its partial answer", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(
      async () =>
        new Response('event: delta\ndata: {"content":"Partial"}\n\n', {
          headers: { "Content-Type": "text/event-stream" },
        }),
    ),
  );
  const onDelta = vi.fn();
  await expect(
    sendChatWithStream({ question: "Tell me about coffee" }, onDelta),
  ).rejects.toMatchObject({ status: 502 });
  expect(onDelta).toHaveBeenCalledWith("Partial");
});

test("navigation opens on demand and follows the guide anchor", async () => {
  const user = userEvent.setup();
  render(<Website />);
  const toggle = screen.getByRole("button", { name: "Open navigation" });
  await user.click(toggle);
  expect(toggle.getAttribute("aria-expanded")).toBe("true");
  const guide = screen
    .getByRole("navigation")
    .querySelector('a[href="#guide"]')!;
  await user.click(guide);
  expect(toggle.getAttribute("aria-expanded")).toBe("false");
  expect(document.querySelector("#guide")).toBeTruthy();
});

test("chat validates input, shows pending, retries and renders API responses", async () => {
  let resolve: (r: Response) => void = () => {};
  const chatCalls: RequestInit[] = [];
  let attempt = 0;
  const fetchMock = vi.fn(async (url: string, config?: RequestInit) => {
    if (url === "/ready") return new Response(null, { status: 200 });
    if (url.endsWith("/chat/session")) {
      return Response.json(
        config?.method === "DELETE"
          ? { status: "reset", memory_status: "reset" }
          : { memory_status: "missing", messages: [] },
      );
    }
    chatCalls.push(config ?? {});
    attempt += 1;
    if (attempt === 1) {
      return await new Promise<Response>((r) => {
        resolve = r;
      });
    }
    return Response.json({ answer: "Keep it refrigerated at 2–6°C." });
  });
  vi.stubGlobal("fetch", fetchMock);
  const user = userEvent.setup();
  render(<Website />);
  await user.click(screen.getByRole("button", { name: "Open Brew Buddy" }));
  const input = screen.getByRole("textbox", { name: "Your question" });
  const send = screen.getByRole("button", {
    name: "Send message",
  }) as HTMLButtonElement;
  expect(send.disabled).toBe(true);
  fireEvent.change(input, { target: { value: "a".repeat(501) } });
  expect(send.disabled).toBe(true);
  fireEvent.change(input, {
    target: { value: "How should I store cold brew?" },
  });
  await user.type(input, "{Enter}");
  expect(screen.getByRole("status").textContent).toContain("brewing a reply");
  expect(JSON.parse(String(chatCalls[0].body))).toEqual({
    question: "How should I store cold brew?",
  });
  resolve(new Response(null, { status: 503 }));
  await user.click(await screen.findByRole("button", { name: "Retry" }));
  await screen.findByText("Keep it refrigerated at 2–6°C.");
  await user.click(screen.getByRole("button", { name: "Clear conversation" }));
  expect(screen.queryByText("Keep it refrigerated at 2–6°C.")).toBeNull();
  await user.keyboard("{Escape}");
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(document.activeElement).toBe(
    screen.getByRole("button", { name: "Open Brew Buddy" }),
  );
});

test("chat sends bounded conversation history on follow-up turns", async () => {
  const chatCalls: RequestInit[] = [];
  let attempt = 0;
  const fetchMock = vi.fn(async (url: string, config?: RequestInit) => {
    if (url === "/ready") return new Response(null, { status: 200 });
    if (url.endsWith("/chat/session")) {
      return Response.json({ memory_status: "missing", messages: [] });
    }
    chatCalls.push(config ?? {});
    attempt += 1;
    if (attempt === 1) {
      return Response.json({
        answer: "Cold brew has coffee and water.",
        status: "answered",
      });
    }
    return Response.json({
      answer: "One 200 ml bottle has about 150 mg caffeine.",
      status: "answered",
    });
  });
  vi.stubGlobal("fetch", fetchMock);
  const user = userEvent.setup();
  render(<Website />);
  await user.click(screen.getByRole("button", { name: "Open Brew Buddy" }));
  const input = screen.getByRole("textbox", { name: "Your question" });

  await user.type(input, "Tell me about cold brew.{Enter}");
  await screen.findByText("Cold brew has coffee and water.");

  await user.type(input, "How much caffeine does it have?{Enter}");
  await screen.findByText("One 200 ml bottle has about 150 mg caffeine.");

  expect(JSON.parse(String(chatCalls[0].body))).toEqual({
    question: "Tell me about cold brew.",
  });
  expect(JSON.parse(String(chatCalls[1].body))).toEqual({
    question: "How much caffeine does it have?",
    history: [
      { role: "user", content: "Tell me about cold brew." },
      { role: "assistant", content: "Cold brew has coffee and water." },
    ],
  });
});

test("staff requires a session, searches orders, edits and saves a draft, then signs out", async () => {
  const order = {
    order_id: "DB-100",
    customer_name: "Sample Buyer",
    customer_phone: "5550100",
    status: "shipped",
    pincode: "123456",
    items: "Coffee",
    created_at: "2026-12-10",
  };
  const fetchMock = vi.fn(async (url: string, config: RequestInit) => {
    if (url.endsWith("/session"))
      return new Response(null, {
        status: config.method === "GET" ? 401 : 204,
      });
    if (url.includes("/flags?"))
      return Response.json({
        delayed_shipment_count: 0,
        multiple_open_ticket_customer_count: 0,
        delayed_shipments: [],
        multiple_open_ticket_customers: [],
      });
    if (url.includes("/tickets/open?"))
      return Response.json({
        total_open_tickets: 1,
        tickets: [
          {
            ticket: {
              ticket_id: "T-1",
              message: "Where is my parcel?",
              customer_phone: "5550100",
            },
            suggested_reply: "Let us check.",
            latest_order: null,
          },
        ],
      });
    if (url.endsWith("/orders/search"))
      return Response.json({ orders: [order], total_orders: 1 });
    return Response.json({
      draft_text: "I will check the shipment.",
      sent: false,
    });
  });
  vi.stubGlobal("fetch", fetchMock);
  const user = userEvent.setup();
  render(<Staff />);
  const input = await screen.findByLabelText("Staff credential");
  expect(screen.queryByText("Open tickets")).toBeNull();
  await user.type(input, "test-only");
  await user.click(screen.getByRole("button", { name: "Sign in" }));
  await screen.findByText("T-1");
  await user.type(screen.getByLabelText("Phone, order ID or AWB"), "DB-100");
  await user.click(screen.getByRole("button", { name: "Search" }));
  await screen.findByText("DB-100");
  await user.click(screen.getByText("T-1"));
  const draft = screen.getByLabelText("Reply draft");
  await user.clear(draft);
  await user.type(draft, "I will check the shipment.");
  await user.click(screen.getByRole("button", { name: "Save draft" }));
  await screen.findByText("Draft saved · Unsent");
  expect(
    fetchMock.mock.calls.some(
      ([url, config]) => url.endsWith("/T-1/draft") && config.method === "PUT",
    ),
  ).toBe(true);
  await user.click(screen.getByRole("button", { name: "Sign out" }));
  await screen.findByLabelText("Staff credential");
  expect(screen.queryByText("T-1")).toBeNull();
  expect(localStorage.length + sessionStorage.length).toBe(0);
});

test("chat preserves preference turns, clears history completely, and retries without duplicating turns", async () => {
  const chatCalls: RequestInit[] = [];
  let deleted = false;
  let attempt = 0;
  const fetchMock = vi.fn(async (url: string, config?: RequestInit) => {
    if (url === "/ready") return new Response(null, { status: 200 });
    if (url.endsWith("/chat/session")) {
      if (config?.method === "DELETE") deleted = true;
      return Response.json({ memory_status: "reset", messages: [] });
    }
    chatCalls.push(config ?? {});
    attempt += 1;
    if (attempt === 1) {
      return Response.json({
        answer: "Would you prefer hot coffee or ready-to-drink cold coffee?",
        status: "answered",
      });
    }
    if (attempt === 2) return new Response(null, { status: 503 });
    if (attempt === 3) {
      return Response.json({
        answer: "Instant coffee matches your hot coffee preference.",
        status: "answered",
      });
    }
    return Response.json({
      answer: "Hey! Welcome to Daily Brew.",
      status: "answered",
    });
  });
  vi.stubGlobal("fetch", fetchMock);
  const user = userEvent.setup();
  render(<Website />);
  await user.click(screen.getByRole("button", { name: "Open Brew Buddy" }));
  const input = screen.getByRole("textbox", { name: "Your question" });

  await user.type(input, "I want something easy.{Enter}");
  await screen.findByText(
    "Would you prefer hot coffee or ready-to-drink cold coffee?",
  );

  await user.type(input, "Hot coffee.{Enter}");
  await user.click(await screen.findByRole("button", { name: "Retry" }));
  await screen.findByText("Instant coffee matches your hot coffee preference.");
  expect(screen.getAllByText("Hot coffee.")).toHaveLength(1);
  expect(JSON.parse(String(chatCalls[2].body))).toEqual({
    question: "Hot coffee.",
    history: [
      { role: "user", content: "I want something easy." },
      {
        role: "assistant",
        content: "Would you prefer hot coffee or ready-to-drink cold coffee?",
      },
    ],
  });

  await user.click(screen.getByRole("button", { name: "Clear conversation" }));
  expect(deleted).toBe(true);
  await user.type(input, "hi{Enter}");
  await screen.findByText("Hey! Welcome to Daily Brew.");
  expect(JSON.parse(String(chatCalls[3].body))).toEqual({
    question: "hi",
  });
});

test("chat restores persisted session messages on open and renders SSE stream plus product and outlet cards", async () => {
  const sseBody = new ReadableStream({
    start(controller) {
      const enc = new TextEncoder();
      controller.enqueue(
        enc.encode('event: delta\ndata: {"content":"Original Cold Brew "}\n\n'),
      );
      controller.enqueue(
        enc.encode(
          `event: done\ndata: ${JSON.stringify({
            answer: "Original Cold Brew is ₹149 and available at Central.",
            status: "answered",
            retrieval_status: "DATABASE",
            verification_decision: "PASS",
            correction_attempted: false,
            memory_status: "persisted",
            products: [
              {
                id: "original_cold_brew",
                sku: "DB-CB-200",
                name: "Original Cold Brew",
                size: "200 ml",
                price_inr: 149,
                availability: "available",
                stock_quantity: 48,
                rating: 4.8,
              },
            ],
            outlets: [
              {
                outlet_id: "daily-brew-ahmedabad-central",
                name: "Daily Brew Ahmedabad Central",
                city: "Ahmedabad",
                locality: "Navrangpura / C.G. Road",
                opening_hours: "8:00 AM – 10:00 PM daily",
                demo_address: "Fictional Demo Address",
                outlet_status: "open",
              },
            ],
            suggested_followups: ["Do you have anything cheaper?"],
          })}\n\n`,
        ),
      );
      controller.close();
    },
  });

  const fetchMock = vi.fn(async (url: string) => {
    if (url === "/ready") return new Response(null, { status: 200 });
    if (url.endsWith("/chat/session")) {
      return Response.json({
        conversation_id: "abc12345",
        memory_status: "persisted",
        messages: [
          { role: "user", content: "I like cold coffee." },
          {
            role: "assistant",
            content:
              "Great! Do you prefer ready-to-drink cold brew or making it at home?",
          },
        ],
      });
    }
    return new Response(sseBody, {
      status: 200,
      headers: { "Content-Type": "text/event-stream" },
    });
  });
  vi.stubGlobal("fetch", fetchMock);
  const user = userEvent.setup();
  render(<Website />);
  await user.click(screen.getByRole("button", { name: "Open Brew Buddy" }));
  await screen.findByText("I like cold coffee.");
  const input = screen.getByRole("textbox", { name: "Your question" });
  await user.type(input, "What is its price and which outlet has it?{Enter}");
  await screen.findByText(
    "Original Cold Brew is ₹149 and available at Central.",
  );
  await screen.findByText("Original Cold Brew (200 ml)");
  await screen.findByText("Daily Brew Ahmedabad Central");
  await screen.findByRole("button", { name: "Do you have anything cheaper?" });
});
