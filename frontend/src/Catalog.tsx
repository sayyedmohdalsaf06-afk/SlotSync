import { useState } from "react";
import {
  ArrowUpRight,
  CalendarDays,
  MapPin,
  Search,
  X,
  LayoutGrid,
  List,
  Clock3,
  Check,
  ArrowDownWideNarrow,
} from "lucide-react";
import { type Snapshot, type Workshop } from "./api";
import { Art, design } from "./Art";

export function Meta({
  event,
}: {
  event: Pick<Workshop, "starts_at" | "venue">;
}) {
  const date = new Date(event.starts_at);
  return (
    <div className="meta">
      <span>
        <CalendarDays />
        {date.toLocaleDateString("en-US", {
          weekday: "short",
          month: "short",
          day: "numeric",
        })}
      </span>
      <span title={date.toLocaleString(undefined, { timeZoneName: "short" })}>
        <Clock3 />
        {date.toLocaleTimeString("en-US", {
          hour: "numeric",
          minute: "2-digit",
        })}
      </span>
      <span>
        <MapPin />
        {event.venue}
      </span>
    </div>
  );
}

export function Catalog({ data }: { data: Snapshot }) {
  const [query, setQuery] = useState("");
  const [topic, setTopic] = useState("All");
  const [list, setList] = useState(false);
  const [sort, setSort] = useState("Soonest");
  const topics = [
    "All",
    ...new Set(data.catalog.map((item) => design(item.title)[0])),
  ];
  const visible = data.catalog.filter(
    (item) =>
      (topic === "All" || design(item.title)[0] === topic) &&
      (item.title + " " + item.venue + " " + design(item.title)[0])
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
  );
  if (sort === "Most seats")
    visible.sort((a, b) => b.available_seats - a.available_seats);
  return (
    <>
      <section className="heading">
        <div>
          <h1>
            Upcoming workshops
            <svg className="rays" viewBox="0 0 38 42" aria-hidden="true">
              <path
                d="M5 23L13 4M13 29L31 14M18 37L34 34"
                stroke="currentColor"
                strokeWidth="5"
                strokeLinecap="round"
              />
            </svg>
          </h1>
          <p>Find a workshop and reserve your seat.</p>
        </div>
        <label className="search">
          <Search />
          <input
            aria-label="Search workshops"
            placeholder="Search workshops..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          {query && (
            <button aria-label="Clear search" onClick={() => setQuery("")}>
              <X />
            </button>
          )}
        </label>
      </section>
      <div className="toolbar">
        <div className="filters">
          {topics.map((t) => (
            <button
              key={t}
              aria-pressed={topic === t}
              onClick={() => setTopic(t)}
            >
              {t === "All" ? "All workshops" : t}
            </button>
          ))}
        </div>
        <div className="tools">
          <label className="sort">
            <ArrowDownWideNarrow />
            <select
              aria-label="Sort workshops"
              value={sort}
              onChange={(e) => setSort(e.target.value)}
            >
              <option>Soonest</option>
              <option>Most seats</option>
            </select>
          </label>
          <div className="toggle">
            <button
              aria-label="Grid view"
              aria-pressed={!list}
              onClick={() => setList(false)}
            >
              <LayoutGrid />
            </button>
            <button
              aria-label="List view"
              aria-pressed={list}
              onClick={() => setList(true)}
            >
              <List />
            </button>
          </div>
        </div>
      </div>
      <section
        className={list ? "cards rows" : "cards"}
        aria-label="Upcoming workshops"
      >
        {visible.map((item) => {
          const booking = data.bookings.find((b) => b.workshop_id === item.id);
          const hold = data.holds.find((h) => h.workshop_id === item.id);
          const n = item.available_seats;
          return (
            <a className="card" key={item.id} href={"#/workshops/" + item.id}>
              <Art title={item.title} />
              <span className="availability">
                {booking ? (
                  <>
                    <Check />
                    Booked
                  </>
                ) : hold ? (
                  <>
                    <Clock3 />
                    On hold
                  </>
                ) : (
                  <>
                    <i className={n ? "" : "gray"} />
                    {n
                      ? n + (n === 1 ? " seat left" : " seats left")
                      : "No seats free"}
                  </>
                )}
              </span>
              <div className="info">
                <div className="tag">{design(item.title)[0]}</div>
                <h2>{item.title}</h2>
                <Meta event={item} />
              </div>
              <span className="circle">
                <ArrowUpRight />
              </span>
            </a>
          );
        })}
      </section>
      {!visible.length && (
        <div className="empty">
          <h2>
            {data.catalog.length
              ? "No workshops match"
              : "No upcoming workshops"}
          </h2>
          {data.catalog.length > 0 && (
            <button
              className="outline"
              onClick={() => {
                setTopic("All");
                setQuery("");
              }}
            >
              Clear filters
            </button>
          )}
        </div>
      )}
    </>
  );
}
