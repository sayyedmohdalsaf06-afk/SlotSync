import { useEffect, useState } from "react";
import { Check, Copy, RefreshCw, Timer, Ticket, ArrowLeft } from "lucide-react";
import { type Booking, type Hold, type Snapshot, api } from "./api";
import { QRCodeCanvas } from "qrcode.react";
import { Meta } from "./Catalog";
import { Art, design } from "./Art";

export type Action = (
  name: string,
  operation: () => Promise<unknown>,
) => Promise<void>;
export function Receipt({ booking: b, run, busy }: { booking: Booking; run: Action; busy: string }) {
  const [copy, setCopy] = useState("Copy reference");
  return (
    <section className="panel receipt">
      <strong className="success">
        <Check />
        Booking confirmed
      </strong>
      <h2>{b.title}</h2>
      <Meta event={b} />
      <div className="stub">
        <b>Seat {b.seat_label}</b>
        <QRCodeCanvas value={b.booking_ref} marginSize={4} title="Ticket QR code containing your booking reference" />
        <p>Booking reference</p>
        <code>{b.booking_ref}</code>
        <button
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(b.booking_ref);
              setCopy("Copied");
            } catch {
              setCopy("Select the reference above to copy");
            }
          }}
        >
          <Copy />
          {copy}
        </button>
      </div>
      <button className="outline" disabled={!!busy} onClick={() => {
        if (window.confirm("Cancel this booking and release your seat?")) void run("cancel", () => api.cancel(b.hold_id));
      }}>Cancel booking</button>
    </section>
  );
}

function Review({
  hold,
  received,
  busy,
  run,
  expire,
}: {
  hold: Hold;
  received: number;
  busy: string;
  run: Action;
  expire: () => void;
}) {
  const [payment, setPayment] = useState("approved");
  const [declined, setDeclined] = useState(false);
  const end =
    received + Date.parse(hold.expires_at) - Date.parse(hold.server_time);
  const [now, setNow] = useState(() => performance.now());
  const left = Math.max(0, Math.ceil((end - now) / 1000));
  useEffect(() => {
    const interval = setInterval(() => setNow(performance.now()), 250);
    return () => clearInterval(interval);
  }, []);
  useEffect(() => {
    if (!left && !busy) expire();
  }, [left, busy, expire]);
  return (
    <>
      <h2>Review your hold</h2>
      <p>
        Seat <b>{hold.seat_label}</b> is on hold for you.
      </p>
      <div className="timer">
        <Timer />{" "}
        <span role="timer">
          {String(Math.floor(left / 60)).padStart(2, "0")}:
          {String(left % 60).padStart(2, "0")}
        </span>{" "}
        remaining
      </div>
      <p role="status">
        {!left
          ? "Checking your booking…"
          : (left <= 60 ? "One minute or less left. " : "") +
            "Confirm before " +
            new Date(hold.expires_at).toLocaleTimeString() +
            "."}
      </p>
      <label className="checkout">Simulated payment
        <select value={payment} onChange={e => { setPayment(e.target.value); setDeclined(false); }}>
          <option value="approved">Demo card · approve payment</option>
          <option value="declined">Demo card · decline payment</option>
        </select>
      </label>
      {declined && <p role="alert">Demo payment declined. Choose the approved demo card to retry.</p>}
      <button
        className="primary"
        disabled={!left || !!busy}
        onClick={() => payment === "declined" ? setDeclined(true) : run("confirm", () => api.confirm(hold.hold_id))}
      >
        {busy === "confirm" ? "Confirming…" : "Confirm booking"}
      </button>
      <button
        className="outline"
        disabled={!left || !!busy}
        onClick={() => run("release", () => api.release(hold.hold_id))}
      >
        Release seat
      </button>
    </>
  );
}

export function Reservation({
  data,
  run,
  busy,
  signIn,
  refresh,
  expire,
}: {
  data: Snapshot;
  run: Action;
  busy: string;
  signIn: () => void;
  refresh: () => void;
  expire: () => void;
}) {
  const event = data.detail!;
  const [choice, setChoice] = useState("");
  const receipt = data.bookings.find((b) => b.workshop_id === event.id);
  const hold = data.holds.find((h) => h.workshop_id === event.id);
  const free = event.seats.filter((s) => s.status === "available");
  const selected = free.some((s) => s.label === choice) ? choice : "";
  const closed = Date.parse(event.starts_at) <= Date.now();
  const taken = receipt?.seat_label ?? hold?.seat_label;
  useEffect(() => {
    if (taken || !selected) setChoice("");
  }, [taken, selected]);
  return (
    <>
      <a className="back" href="#/">
        <ArrowLeft />
        All workshops
      </a>
      <div className="details">
        <section className="panel place">
          <div className="tag">{design(event.title)[0]}</div>
          <h1>{event.title}</h1>
          <Meta event={event} />
          <div className="seatHeader">
            <h2>{taken ? "Seat map" : "Choose a seat"}</h2>
            <button disabled={!!busy} onClick={refresh}>
              <RefreshCw /> Refresh
            </button>
          </div>
          <div className="seats" role="radiogroup" aria-label="Workshop seats">
            {event.seats.map(({ label, status }) => (
              <label key={label} className={taken === label ? "mine" : status}>
                <input
                  type="radio"
                  name="seat"
                  value={label}
                  aria-label={label}
                  aria-describedby={"status-" + label}
                  checked={(taken || selected) === label}
                  disabled={
                    !!busy || !!taken || closed || status !== "available"
                  }
                  onChange={() => setChoice(label)}
                />
                <b>{label}</b>
                <small id={"status-" + label}>
                  {taken === label ? "Yours" : status}
                </small>
              </label>
            ))}
          </div>
        </section>
        <aside>
          {receipt ? (
            <>
              <Receipt booking={receipt} run={run} busy={busy} />
              <a href="#/bookings" className="primary">
                My bookings
              </a>
            </>
          ) : (
            <section className="panel summary">
              <Art title={event.title} />
              <div className="pad">
                {hold ? (
                  <Review
                    key={hold.hold_id}
                    {...{ hold, busy, run, expire }}
                    received={data.received}
                  />
                ) : (
                  <>
                    <h2>
                      {closed
                        ? "Workshop closed"
                        : !free.length
                          ? event.seats.some((s) => s.status === "held")
                            ? "All remaining seats are on hold"
                            : "Workshop full"
                          : selected
                            ? "Seat " + selected
                            : "Your seat"}
                    </h2>
                    {closed || !free.length ? (
                      <a className="outline" href="#/">
                        Browse workshops
                      </a>
                    ) : (
                      <>
                        <p>
                          Choose one seat. You’ll have up to{" "}
                          {event.hold_seconds / 60} minutes to confirm it.
                        </p>
                        <button
                          className="primary"
                          disabled={!selected || !!busy}
                          onClick={() =>
                            data.account
                              ? run("hold", () =>
                                  api.reserve(event.id, selected),
                                )
                              : signIn()
                          }
                        >
                          {busy === "hold"
                            ? "Holding…"
                            : !selected
                              ? "Select a seat"
                              : data.account
                                ? "Hold " + selected
                                : "Sign in to hold " + selected}
                        </button>
                      </>
                    )}
                  </>
                )}
              </div>
            </section>
          )}
        </aside>
      </div>
    </>
  );
}

export function History({ data, run, busy }: { data: Snapshot; run: Action; busy: string }) {
  return (
    <>
      <h1>My bookings</h1>
      <div className="cards history">
        {data.holds.map((h) => (
          <a
            className="panel receipt"
            key={h.hold_id}
            href={"#/workshops/" + h.workshop_id}
          >
            <Timer /> Seat {h.seat_label} on hold
            <h2>{data.catalog.find((w) => w.id === h.workshop_id)?.title}</h2>
            Resume review →
          </a>
        ))}
        {data.bookings.map((b) => (
          <Receipt key={b.hold_id} booking={b} run={run} busy={busy} />
        ))}
      </div>
      {!data.bookings.length && !data.holds.length && (
        <div className="empty">
          <Ticket />
          <h2>You haven’t booked a workshop yet.</h2>
          <a className="primary" href="#/">
            Browse workshops
          </a>
        </div>
      )}
    </>
  );
}
