import { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { ArrowRight, CalendarDays, LogOut, Ticket } from "lucide-react";
import "@fontsource-variable/dm-sans";
import "@fontsource-variable/space-grotesk";
import "./style.css";
import { api, ApiError, snapshot, type Snapshot } from "./api";
import { Catalog } from "./Catalog";
import { Reservation, History, type Action } from "./Reservation";

import { AccountDialog } from "./AccountDialog";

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
    const interval = setInterval(refresh, id ? 3000 : 30000);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      clearInterval(interval);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [id, load, route, modal, revision]);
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
      if (route === location.hash) await load(message);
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
              <span>{account.name}</span>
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
            <History data={data} run={run} busy={busy} />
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
      {modal && <AccountDialog close={() => setModal(false)} />}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
