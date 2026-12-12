import { useEffect, useRef, useState } from "react";
import { ArrowUp, Coffee, RotateCcw, X } from "lucide-react";
import {
  api,
  ApiError,
  sendChatWithStream,
  type ChatHistoryTurn,
  type ChatSessionResponse,
  type OutletCard,
  type ProductCard,
} from "./api";

const suggestions = [
  "What coffees do you offer?",
  "How should I store cold brew?",
  "Best coffee under ₹200",
  "Where are your outlets?",
];

type Turn = {
  question: string;
  answer?: string;
  streaming?: string;
  error?: string;
  retryAt?: number;
  products?: ProductCard[];
  outlets?: OutletCard[];
  followups?: string[];
};

function groupSessionMessages(
  messages: ChatSessionResponse["messages"],
): Turn[] {
  const restored: Turn[] = [];
  for (const item of messages) {
    if (item.role === "user") {
      restored.push({ question: item.content });
    } else if (item.role === "assistant" && restored.length > 0) {
      const last = restored[restored.length - 1];
      if (!last.answer) last.answer = item.content;
    }
  }
  return restored;
}

export function Chat({
  open,
  setOpen,
}: {
  open: boolean;
  setOpen: (open: boolean) => void;
}) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [ready, setReady] = useState<boolean | null>(null);
  const [memoryStatus, setMemoryStatus] = useState<string | null>(null);
  const request = useRef<AbortController | null>(null);
  const panel = useRef<HTMLElement>(null);
  const launcher = useRef<HTMLButtonElement>(null);
  const list = useRef<HTMLDivElement>(null);

  const nextRetry = Math.min(...turns.map((turn) => turn.retryAt ?? Infinity));
  useEffect(() => {
    if (!Number.isFinite(nextRetry)) return;
    const timer = window.setTimeout(
      () => {
        setTurns((current) =>
          current.map((turn) =>
            turn.retryAt && turn.retryAt <= Date.now()
              ? { ...turn, retryAt: undefined }
              : turn,
          ),
        );
      },
      Math.min(2_147_483_647, Math.max(0, nextRetry - Date.now())),
    );
    return () => window.clearTimeout(timer);
  }, [nextRetry]);

  useEffect(() => {
    if (!open) return;
    panel.current?.focus();
    const controller = new AbortController();
    fetch("/ready", { signal: controller.signal, cache: "no-store" }).then(
      (response) => setReady(response.ok),
      () => {
        if (!controller.signal.aborted) setReady(false);
      },
    );
    api<ChatSessionResponse>(
      "/chat/session",
      "GET",
      undefined,
      controller.signal,
    ).then(
      (session) => {
        if (controller.signal.aborted || !session) return;
        setMemoryStatus(session.memory_status);
        if (session.messages?.length) {
          setTurns((previous) =>
            previous.length === 0
              ? groupSessionMessages(session.messages)
              : previous,
          );
        }
      },
      () => {
        // Ignore session bootstrap errors when unavailable
      },
    );
    return () => controller.abort();
  }, [open]);

  useEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [turns, busy, open]);

  function close() {
    setOpen(false);
    launcher.current?.focus();
  }

  function clear() {
    request.current?.abort();
    request.current = null;
    setTurns([]);
    setInput("");
    setBusy(false);
    api("/chat/session", "DELETE").then(
      () => setMemoryStatus("reset"),
      () => setMemoryStatus(null),
    );
  }

  async function send(value: string, retry?: number) {
    const question = value.trim();
    if (request.current || !question || [...question].length > 500) return;
    const priorTurns = retry === undefined ? turns : turns.slice(0, retry);
    const history: ChatHistoryTurn[] = priorTurns
      .filter((t): t is { question: string; answer: string } =>
        Boolean(t.answer),
      )
      .flatMap((t) => [
        { role: "user" as const, content: t.question },
        { role: "assistant" as const, content: t.answer },
      ])
      .slice(-10);
    const controller = new AbortController();
    request.current = controller;
    setInput("");
    setBusy(true);
    const update = (turn: Turn) =>
      setTurns((previous) =>
        retry === undefined
          ? [...previous, turn]
          : previous.map((old, i) => (i === retry ? turn : old)),
      );
    update({ question });
    try {
      const result = await sendChatWithStream(
        history.length > 0 ? { question, history } : { question },
        (partial) => {
          if (!controller.signal.aborted) {
            setTurns((previous) =>
              previous.map((turn, i) =>
                i === (retry ?? previous.length - 1)
                  ? { question, streaming: partial }
                  : turn,
              ),
            );
          }
        },
        controller.signal,
      );
      if (!controller.signal.aborted) {
        if (result.memory_status) setMemoryStatus(result.memory_status);
        setTurns((previous) =>
          previous.map((turn, i) =>
            i === (retry ?? previous.length - 1)
              ? {
                  question,
                  answer: result.answer,
                  products: result.products,
                  outlets: result.outlets,
                  followups: result.suggested_followups,
                }
              : turn,
          ),
        );
      }
      setReady(true);
    } catch (error) {
      if (!controller.signal.aborted)
        setTurns((previous) =>
          previous.map((turn, i) =>
            i === (retry ?? previous.length - 1)
              ? {
                  question,
                  error:
                    error instanceof ApiError
                      ? error.message
                      : "Could not connect. The demo may be waking up. Please try again.",
                  retryAt:
                    error instanceof ApiError && error.retryAfter
                      ? Date.now() +
                        Math.min(error.retryAfter, 86400 * 365) * 1000
                      : undefined,
                }
              : turn,
          ),
        );
    } finally {
      if (request.current === controller) {
        request.current = null;
        setBusy(false);
      }
    }
  }

  return (
    <>
      {open && (
        <section
          ref={panel}
          tabIndex={-1}
          className="chat-panel"
          role="dialog"
          aria-labelledby="chat-title"
          onKeyDown={(event) => {
            if (event.key === "Escape") close();
          }}
        >
          <header className="chat-header">
            <div className="chat-icon">
              <Coffee size={20} />
            </div>
            <div>
              <h2 id="chat-title">Brew Buddy</h2>
              <span>Daily Brew support</span>
            </div>
            <button
              type="button"
              className="icon-button ml-auto"
              onClick={clear}
              aria-label="Clear conversation"
              title="Clear conversation"
            >
              <RotateCcw size={17} />
            </button>
            <button
              type="button"
              className="icon-button"
              onClick={close}
              aria-label="Close chat"
            >
              <X size={21} />
            </button>
          </header>
          <div className="chat-log" ref={list} role="log" aria-live="polite">
            <p className="bubble">
              Hi! I’m Brew Buddy. Ask me about our coffees, prices, outlets,
              brewing, storage, or anything general!
            </p>
            {ready === false && (
              <p className="chat-note">
                Brew Buddy may be waking up. The first request can take about a
                minute.
              </p>
            )}
            {memoryStatus === "degraded" && (
              <p className="chat-note">
                Persistent session memory is temporarily degraded.
              </p>
            )}
            {turns.length === 0 && (
              <div className="suggestions">
                {suggestions.map((q) => (
                  <button type="button" key={q} onClick={() => void send(q)}>
                    {q}
                  </button>
                ))}
              </div>
            )}
            {turns.map((turn, i) => (
              <div className="chat-turn" key={i}>
                <p className="bubble sent">{turn.question}</p>
                {turn.streaming && !turn.answer && (
                  <p className="bubble">{turn.streaming}</p>
                )}
                {turn.answer && <p className="bubble">{turn.answer}</p>}
                {turn.products && turn.products.length > 0 && (
                  <div className="chat-cards" aria-label="Product options">
                    {turn.products.slice(0, 3).map((p) => (
                      <div className="chat-card" key={p.id}>
                        <strong>
                          {p.name} ({p.size})
                        </strong>
                        <span>
                          ₹{Math.round(p.price_inr)} ·{" "}
                          {p.availability.replace(/_/g, " ")} · ★{p.rating}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
                {turn.outlets && turn.outlets.length > 0 && (
                  <div className="chat-cards" aria-label="Demo outlets">
                    {turn.outlets.slice(0, 3).map((o) => (
                      <div className="chat-card" key={o.outlet_id}>
                        <strong>{o.name}</strong>
                        <span>
                          {o.locality} · {o.opening_hours}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
                {i === turns.length - 1 &&
                  turn.followups &&
                  turn.followups.length > 0 &&
                  !busy && (
                    <div className="suggestions" aria-label="Follow-up options">
                      {turn.followups.map((f) => (
                        <button
                          type="button"
                          key={f}
                          onClick={() => void send(f)}
                        >
                          {f}
                        </button>
                      ))}
                    </div>
                  )}
                {turn.error && (
                  <div className="bubble error">
                    <p>{turn.error}</p>
                    <button
                      type="button"
                      disabled={busy || Boolean(turn.retryAt)}
                      onClick={() => void send(turn.question, i)}
                    >
                      {turn.retryAt ? "Retry later" : "Retry"}
                    </button>
                  </div>
                )}
              </div>
            ))}
            {busy && !turns[turns.length - 1]?.streaming && (
              <p className="bubble" role="status">
                Brew Buddy is brewing a reply…
              </p>
            )}
          </div>
          <form
            className="chat-form"
            onSubmit={(event) => {
              event.preventDefault();
              void send(input);
            }}
          >
            <label className="sr-only" htmlFor="question">
              Your question
            </label>
            <input
              id="question"
              maxLength={1000}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder="Ask a question…"
              aria-describedby="question-length"
              aria-invalid={[...input].length > 500}
            />
            <button
              className="send-button"
              type="submit"
              aria-label="Send message"
              disabled={busy || !input.trim() || [...input].length > 500}
            >
              <ArrowUp size={20} />
            </button>
            <small id="question-length">
              {[...input].length}/500
              {[...input].length > 500 && " · Please shorten your question"}
            </small>
          </form>
        </section>
      )}
      <button
        ref={launcher}
        type="button"
        className="chat-launcher"
        aria-expanded={open}
        aria-label={open ? "Close Brew Buddy" : "Open Brew Buddy"}
        onClick={() => (open ? close() : setOpen(true))}
      >
        {open ? <X size={23} /> : <Coffee size={23} />}
        <span>Brew Buddy</span>
      </button>
    </>
  );
}
