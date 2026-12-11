import { useEffect, useState, type FormEvent } from "react";
import {
  ArrowLeft,
  ClipboardList,
  LogOut,
  Search,
  Truck,
  Users,
} from "lucide-react";
import {
  ApiError,
  api,
  type Draft,
  type Flags,
  type Order,
  type Queue,
  type SearchResult,
  type Ticket,
} from "./api";
import { Brand } from "./Website";

const prefix = "/staff";
const message = (error: unknown) =>
  error instanceof ApiError
    ? error.message
    : "Connection failed. Please try again.";

export function Staff() {
  const [access, setAccess] = useState<"loading" | "anonymous" | "staff">(
    "loading",
  );
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    api(prefix + "/session", "GET", undefined, controller.signal).then(
      () => setAccess("staff"),
      (error) => {
        if (!controller.signal.aborted) {
          setAccess("anonymous");
          if (!(error instanceof ApiError && error.status === 401))
            setFailure(message(error));
        }
      },
    );
    return () => controller.abort();
  }, []);

  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const key = new FormData(form).get("key");
    form.reset();
    setBusy(true);
    setFailure("");
    try {
      await api(prefix + "/session", "POST", { key });
      setAccess("staff");
    } catch (error) {
      setFailure(message(error));
    } finally {
      setBusy(false);
    }
  }

  async function logout() {
    setBusy(true);
    setFailure("");
    try {
      await api(prefix + "/session", "DELETE");
      setAccess("anonymous");
    } catch (error) {
      setFailure(message(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="staff-site">
      <header className="site-header">
        <div className="shell nav-inner">
          <Brand />
          <div className="staff-nav">
            <a href="/">
              <ArrowLeft size={16} /> Coffee site
            </a>
            {access === "staff" && (
              <button
                type="button"
                disabled={busy}
                onClick={() => void logout()}
              >
                <LogOut size={16} /> Sign out
              </button>
            )}
          </div>
        </div>
      </header>
      <main className="shell staff-main">
        {failure && (
          <p role="alert" className="error">
            {failure}
          </p>
        )}
        {access === "loading" && <p role="status">Checking staff session…</p>}
        {access === "anonymous" && (
          <section className="login-card">
            <p className="eyebrow rust">DAILY BREW OPERATIONS</p>
            <h1>Staff sign-in</h1>
            <form onSubmit={(event) => void login(event)}>
              <label htmlFor="staff-key">Staff credential</label>
              <input
                id="staff-key"
                name="key"
                type="password"
                required
                maxLength={512}
                autoComplete="off"
              />
              <button className="button dark" disabled={busy}>
                {busy ? "Signing in…" : "Sign in"}
              </button>
            </form>
          </section>
        )}
        {access === "staff" && (
          <Dashboard
            onExpired={() => {
              setAccess("anonymous");
              setFailure("Your session expired. Sign in again.");
            }}
          />
        )}
      </main>
    </div>
  );
}

function OrderDetails({ order }: { order: Order }) {
  return (
    <div className="order-card">
      <strong>{order.order_id}</strong>{" "}
      <span className="status">{order.status}</span>
      <p>
        {order.customer_name} · {order.customer_phone}
      </p>
      <p>
        {order.items} · Pin code {order.pincode}
      </p>
      {order.awb && (
        <p>
          AWB {order.awb} {order.courier && `· ${order.courier}`}
        </p>
      )}
      <p>
        Created {order.created_at}
        {order.shipped_at && ` · Shipped ${order.shipped_at}`}
      </p>
    </div>
  );
}

function TicketCard({
  item,
  onError,
}: {
  item: Ticket;
  onError: (error: unknown) => string;
}) {
  const [text, setText] = useState(
    item.saved_draft?.draft_text ?? item.suggested_reply,
  );
  const [saved, setSaved] = useState(Boolean(item.saved_draft));
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const id = item.ticket.ticket_id;
  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const data = await api<Draft>(
        `${prefix}/tickets/${encodeURIComponent(id)}/draft`,
        "PUT",
        { draft_text: text },
      );
      setText(data.draft_text);
      setSaved(true);
    } catch (error) {
      setError(onError(error));
    } finally {
      setBusy(false);
    }
  }
  return (
    <details className="ticket">
      <summary>
        {id}{" "}
        <span className="status">
          {item.current_order_status ?? "No linked order"}
        </span>
      </summary>
      <p>
        {item.ticket.channel} · {item.ticket.created_at} ·{" "}
        {item.ticket.customer_phone}
      </p>
      <blockquote>{item.ticket.message}</blockquote>
      {item.latest_order && <OrderDetails order={item.latest_order} />}
      <p>
        <strong>Suggested reply</strong>
      </p>
      <p>{item.suggested_reply}</p>
      <form onSubmit={(event) => void save(event)}>
        <label htmlFor={`draft-${id}`}>Reply draft</label>
        <textarea
          id={`draft-${id}`}
          rows={4}
          maxLength={2000}
          value={text}
          disabled={busy}
          onChange={(event) => {
            setText(event.target.value);
            setSaved(false);
          }}
        />
        <button className="button dark" disabled={busy || !text.trim()}>
          {busy ? "Saving…" : "Save draft"}
        </button>
        {saved && <p role="status">Draft saved · Unsent</p>}
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
      </form>
    </details>
  );
}

function Pager({
  label,
  page,
  size,
  total,
  busy,
  go,
}: {
  label: string;
  page: number;
  size: number;
  total: number;
  busy: boolean;
  go: (page: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / size));
  if (!total && page === 0) return null;
  return (
    <nav aria-label={label} className="pager">
      <button
        type="button"
        disabled={busy || page === 0}
        onClick={() => go(page - 1)}
      >
        Previous
      </button>
      <span>
        Page {page + 1} of {pages} · {total} records
      </span>
      <button
        type="button"
        disabled={busy || page + 1 >= pages}
        onClick={() => go(page + 1)}
      >
        Next
      </button>
    </nav>
  );
}

function Dashboard({ onExpired }: { onExpired: () => void }) {
  const [queue, setQueue] = useState<Queue>();
  const [flags, setFlags] = useState<Flags>();
  const [orders, setOrders] = useState<SearchResult>();
  const [error, setError] = useState("");
  const [searchFailure, setSearchFailure] = useState("");
  const [searching, setSearching] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [size, setSize] = useState(25);
  const [queuePage, setQueuePage] = useState(0);
  const [flagsPage, setFlagsPage] = useState(0);
  const [orderPage, setOrderPage] = useState(0);
  const [query, setQuery] = useState("");
  const [pending, setPending] = useState(true);
  useEffect(() => {
    const controller = new AbortController();
    const params = (page: number) => `?limit=${size}&offset=${page * size}`;
    Promise.all([
      api<Queue>(
        prefix + "/tickets/open" + params(queuePage),
        "GET",
        undefined,
        controller.signal,
      ),
      api<Flags>(
        prefix + "/flags" + params(flagsPage),
        "GET",
        undefined,
        controller.signal,
      ),
    ]).then(
      ([q, f]) => {
        setQueue(q);
        setFlags(f);
        setPending(false);
      },
      (error) => {
        if (!controller.signal.aborted) {
          if (error instanceof ApiError && error.status === 401) onExpired();
          setError(message(error));
          setPending(false);
        }
      },
    );
    return () => controller.abort();
  }, [refresh, queuePage, flagsPage, size, onExpired]);

  function report(error: unknown) {
    if (error instanceof ApiError && error.status === 401) onExpired();
    return message(error);
  }

  async function search(query: string, page: number, pageSize = size) {
    if (!query) return;
    setSearching(true);
    setSearchFailure("");
    try {
      setOrders(
        await api<SearchResult>(prefix + "/orders/search", "POST", {
          query,
          limit: pageSize,
          offset: page * pageSize,
        }),
      );
      setQuery(query);
      setOrderPage(page);
    } catch (error) {
      setSearchFailure(report(error));
    } finally {
      setSearching(false);
    }
  }

  return (
    <>
      <p className="eyebrow rust">DAILY BREW OPERATIONS</p>
      <h1>Support desk</h1>
      {error && (
        <p role="alert" className="error">
          {error}{" "}
          <button
            onClick={() => {
              setError("");
              setPending(true);
              setRefresh(refresh + 1);
            }}
          >
            Refresh
          </button>
        </p>
      )}
      <label className="page-size">
        Results per page{" "}
        <select
          value={size}
          disabled={searching || pending}
          onChange={(event) => {
            const next = Number(event.target.value);
            setSize(next);
            setQueuePage(0);
            setFlagsPage(0);
            setPending(true);
            setError("");
            if (query) {
              setOrders(undefined);
              void search(query, 0, next);
            }
          }}
        >
          {[10, 25, 50].map((value) => (
            <option key={value}>{value}</option>
          ))}
        </select>
      </label>
      {pending && <p role="status">Loading dashboard results…</p>}
      <div className="stats">
        <article>
          <ClipboardList />
          <strong>{queue?.total_open_tickets ?? "—"}</strong>Open tickets
        </article>
        <article>
          <Truck />
          <strong>{flags?.delayed_shipment_count ?? "—"}</strong>Delayed
          shipments
        </article>
        <article>
          <Users />
          <strong>{flags?.multiple_open_ticket_customer_count ?? "—"}</strong>
          Customers with multiple tickets
        </article>
      </div>
      <div className="desk">
        <section className="desk-panel" aria-labelledby="order-search-heading">
          <h2 id="order-search-heading">Order search</h2>
          <form
            className="search-form"
            onSubmit={(event) => {
              event.preventDefault();
              const term = String(
                new FormData(event.currentTarget).get("query") ?? "",
              ).trim();
              if (term) {
                setOrders(undefined);
                void search(term, 0);
              }
            }}
          >
            <label htmlFor="order-query">Phone, order ID or AWB</label>
            <div>
              <input id="order-query" name="query" maxLength={64} required />
              <button className="button dark" disabled={searching}>
                <Search size={16} /> Search
              </button>
            </div>
          </form>
          {searching && <p role="status">Searching…</p>}
          {searchFailure && (
            <p role="alert" className="error">
              {searchFailure}
            </p>
          )}
          {orders && (
            <>
              <p role="status">
                {orders.total_orders
                  ? `Showing ${orders.orders.length} of ${orders.total_orders} orders`
                  : "No matching orders."}
              </p>
              {orders.orders.map((order) => (
                <OrderDetails key={order.order_id} order={order} />
              ))}
              <Pager
                label="Order pages"
                page={orderPage}
                size={size}
                total={orders.total_orders}
                busy={searching}
                go={(page) => void search(query, page)}
              />
            </>
          )}
        </section>
        <section className="desk-panel">
          <h2>Operational alerts</h2>
          {flags && !pending && !error && (
            <>
              <h3>Delayed shipments</h3>
              {flags.delayed_shipments.length === 0 && (
                <p>No delayed shipments on this page.</p>
              )}
              <ul>
                {flags.delayed_shipments.map((item) => (
                  <li key={item.order_id}>
                    {item.order_id} · {item.customer_name} ·{" "}
                    {item.days_since_shipment.toFixed(1)} days
                    {item.awb && ` · AWB ${item.awb}`}
                  </li>
                ))}
              </ul>
              <h3>Multiple open tickets</h3>
              {flags.multiple_open_ticket_customers.length === 0 && (
                <p>No matching customers on this page.</p>
              )}
              <ul>
                {flags.multiple_open_ticket_customers.map((item) => (
                  <li key={item.customer_phone}>
                    {item.customer_name ?? item.customer_phone} ·{" "}
                    {item.open_ticket_count} tickets
                  </li>
                ))}
              </ul>
              <Pager
                label="Alert pages"
                page={flagsPage}
                size={size}
                busy={pending}
                total={Math.max(
                  flags.delayed_shipment_count,
                  flags.multiple_open_ticket_customer_count,
                )}
                go={(page) => {
                  setPending(true);
                  setFlagsPage(page);
                }}
              />
            </>
          )}
        </section>
        <section className="desk-panel queue">
          <h2>Open tickets</h2>
          {queue && !pending && !error && (
            <p>
              {queue.total_open_tickets
                ? `Showing ${queue.tickets.length} of ${queue.total_open_tickets} open tickets`
                : "No open tickets."}
            </p>
          )}
          {!pending &&
            !error &&
            queue?.tickets.map((item) => (
              <TicketCard
                key={item.ticket.ticket_id}
                item={item}
                onError={report}
              />
            ))}
          {queue && !pending && !error && (
            <Pager
              label="Ticket pages"
              page={queuePage}
              size={size}
              total={queue.total_open_tickets}
              busy={pending}
              go={(page) => {
                setPending(true);
                setQueuePage(page);
              }}
            />
          )}
        </section>
      </div>
    </>
  );
}
