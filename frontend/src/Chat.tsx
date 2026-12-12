import { useEffect, useRef, useState } from "react";
import { ArrowUp, Coffee, RotateCcw, X } from "lucide-react";
import { api, type ChatHistoryTurn, type ChatResponse } from "./api";

const suggestions = [
  "How should I store cold brew?",
  "How do I make cold brew at home?",
  "How much caffeine is in a bottle?",
  "How long does delivery take?",
];
type Turn = { question: string; answer?: string; error?: string };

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
  const request = useRef<AbortController | null>(null);
  const panel = useRef<HTMLElement>(null);
  const launcher = useRef<HTMLButtonElement>(null);
  const list = useRef<HTMLDivElement>(null);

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
      const result = await api<ChatResponse>(
        "/chat",
        "POST",
        history.length > 0 ? { question, history } : { question },
        controller.signal,
      );
      if (!controller.signal.aborted)
        setTurns((previous) =>
          previous.map((turn, i) =>
            i === (retry ?? previous.length - 1)
              ? { question, answer: result.answer }
              : turn,
          ),
        );
      setReady(true);
    } catch (error) {
      if (!controller.signal.aborted)
        setTurns((previous) =>
          previous.map((turn, i) =>
            i === (retry ?? previous.length - 1)
              ? {
                  question,
                  error:
                    error instanceof Error && error.name === "Error"
                      ? error.message
                      : "Could not connect. Please try again.",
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
              Hi! I’m Brew Buddy. Ask me about your coffee, brewing, storage or
              delivery.
            </p>
            {ready === false && (
              <p className="chat-note">
                Brew Buddy may be temporarily unavailable.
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
                {turn.answer && <p className="bubble">{turn.answer}</p>}
                {turn.error && (
                  <div className="bubble error">
                    <p>{turn.error}</p>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void send(turn.question, i)}
                    >
                      Retry
                    </button>
                  </div>
                )}
              </div>
            ))}
            {busy && (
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
