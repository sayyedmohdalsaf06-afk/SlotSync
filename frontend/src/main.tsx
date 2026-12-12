import { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { ArrowRight, CalendarDays, LogOut, Ticket, X } from "lucide-react";
import "@fontsource-variable/dm-sans";
import "@fontsource-variable/space-grotesk";
import "./style.css";
import { api, ApiError, snapshot, type Snapshot } from "./api";
import { Catalog } from "./Catalog";
import { Reservation, History, type Action } from "./Reservation";

function Login({
  close,
  submit,
  busy,
  error,
}: {
  close: () => void;
  submit: Action;
  busy: string;
  error: string;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  return (
    <dialog
      ref={dialog}
      onCancel={(event) => {
        if (busy) event.preventDefault();
        else close();
      }}
      aria-labelledby="title"
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const fields = new FormData(e.currentTarget);
          submit("login", () =>
            api.login(
              String(fields.get("email")),
              String(fields.get("password")),
            ),
          );
        }}
      >
        <button
          type="button"
          className="close"
          aria-label="Close"
          disabled={!!busy}
          onClick={close}
        >
          <X />
        </button>
        <img src="/mark.svg" alt="" width="44" />
        <h2 id="title">Sign in to SlotSync</h2>
        <p>Use your workshop account to reserve a seat.</p>
        <label>
          Email address
          <input autoComplete="email" required type="email" name="email" />
        </label>
        <label>
          Password
          <input
            required
            type="password"
            name="password"
            autoComplete="current-password"
          />
        </label>
        {error && <p role="alert">{error}</p>}
        <button className="primary" disabled={!!busy}>
          {busy ? "Signing in…" : "Sign in"}
          <ArrowRight />
        </button>
      </form>
    </dialog>
  );
}

function App() {
  const [route, setRoute] = useState(location.hash);
  const id = Number(route.match(/^#\/workshops\/(\d+)$/)?.[1] ?? 0);
  const history = route === "#/bookings";
  const [data, setData] = useState<Snapshot>();
  const [error, setError] = useState("");
  const [offline, setOffline] = useState(false);
  const [modal, setModal] = useState(false);
  const [revision, reload] = useState(0);
  const [busy, setBusy] = useState("");
  const generation = useRef(0);
  const writing = useRef(false);
  const load = useCallback(
    async (message = "") => {
      const current = ++generation.current;
      try {
        const next = await snapshot(id);
        if (current !== generation.current) return;
        setData(next);
        setError(message);
        setOffline(false);
      } catch (err) {
        if (current !== generation.current) return;
        setOffline(true);
        setError(
          err instanceof ApiError
            ? err.message
            : "Could not refresh your session. Check your connection and retry.",
        );
      }
    },
    [id],
  );
  useEffect(() => {
    const change = () => {
      generation.current++;
      setData(undefined);
      setError("");
      setModal(false);
      setRoute(location.hash);
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  useEffect(() => {
    if (!writing.current && !modal) void load();
    const refresh = () => {
      if (!writing.current && !document.hidden && !modal) void load();
    };
    const interval = setInterval(refresh, 30000);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      clearInterval(interval);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [load, route, modal, revision]);
  const run: Action = async (name, operation) => {
    if (writing.current) return;
    writing.current = true;
    generation.current++;
    setBusy(name);
    setError("");
    try {
      await operation();
      if (name === "logout") setData(undefined);
      if (route === location.hash) await load();
      setModal(false);
    } catch (e) {
      const message =
        e instanceof ApiError
          ? e.message
          : "Connection interrupted. Check the saved result before trying again.";
      if (name === "login") setError(message);
      else if (route === location.hash) await load(message);
    } finally {
      setBusy("");
      writing.current = false;
      if (route !== location.hash) reload((n) => n + 1);
    }
  };
  const expire = useCallback(() => {
    void load(
      "Your hold ended. Check your booking or select an available seat.",
    );
  }, [load]);
  const loaded = !!data;
  useEffect(() => {
    if (loaded && !modal) {
      const heading = document.querySelector<HTMLElement>("main h1,main h2");
      if (heading && !document.activeElement?.closest("main,header,dialog")) {
        heading.tabIndex = -1;
        heading.focus({ preventScroll: true });
      }
    }
  }, [loaded, route, modal]);
  const signIn = () => {
    setError("");
    setModal(true);
  };
  const account = data?.account;
  return (
    <>
      <header>
        <div className="wrap bar">
          <a className="brand" href="#/">
            <img src="/mark.svg" alt="" />
            SlotSync
          </a>
          <nav>
            <a className={!history ? "current" : ""} href="#/">
              <CalendarDays />
              Workshops
            </a>
            <a className={history ? "current" : ""} href="#/bookings">
              <Ticket />
              My bookings
            </a>
          </nav>
          {account ? (
            <button
              className="profile"
              disabled={!!busy}
              onClick={() => run("logout", api.logout)}
              title="Sign out"
              aria-label={"Sign out " + account.name}
            >
              <b>{account.name.slice(0, 1)}</b>
              {account.name}
              <LogOut />
            </button>
          ) : (
            <button className="login" onClick={signIn}>
              Sign in
              <ArrowRight />
            </button>
          )}
        </div>
      </header>
      <main className="wrap" aria-busy={!!busy}>
        {error && !modal && (
          <div className="banner" role="alert">
            {error}
            <button onClick={() => load()}>
              {offline ? "Retry" : "Refresh"}
            </button>
          </div>
        )}
        {offline ? (
          <a className="back" href="#/">
            All workshops
          </a>
        ) : !data ? (
          <p role="status">Loading workshops…</p>
        ) : history ? (
          account ? (
            <History data={data} />
          ) : (
            <div className="empty">
              <Ticket />
              <h2>Sign in to see your bookings</h2>
              <button className="primary" onClick={signIn}>
                Sign in
              </button>
            </div>
          )
        ) : data.detail ? (
          <Reservation
            key={id}
            data={data}
            busy={busy}
            run={run}
            refresh={() => load()}
            expire={expire}
            signIn={signIn}
          />
        ) : (
          <Catalog data={data} />
        )}
      </main>
      {modal && (
        <Login
          close={() => setModal(false)}
          submit={run}
          busy={busy}
          error={error}
        />
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
