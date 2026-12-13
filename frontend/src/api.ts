export interface Account {
  id: number;
  name: string;
  email: string;
}
export interface Workshop {
  id: number;
  title: string;
  starts_at: string;
  venue: string;
  hold_seconds: number;
}
export interface Summary extends Workshop {
  available_seats: number;
}
export interface Detail extends Workshop {
  seats: { label: string; status: "available" | "held" | "booked" }[];
}
interface Place {
  hold_id: string;
  workshop_id: number;
  seat_label: string;
}
export interface Hold extends Place {
  server_time: string;
  expires_at: string;
}
export interface Booking extends Place {
  title: string;
  starts_at: string;
  venue: string;
  booking_ref: string;
  confirmed_at: string;
}

export class ApiError extends Error {
  constructor(
    public code: string,
    message: string,
  ) {
    super(message);
  }
}
async function request<T>(
  path: string,
  method = "GET",
  data?: object,
): Promise<T> {
  const r = await fetch("/api/v1/" + path, {
    method,
    signal: AbortSignal.timeout(12000),
    cache: "no-store",
    ...(data
      ? {
          body: JSON.stringify(data),
          headers: { "Content-Type": "application/json" },
        }
      : {}),
  });
  if (r.status === 204) return undefined as T;
  if (!r.headers.get("content-type")?.includes("application/json"))
    throw Error("Server unavailable");
  const result = await r.json();
  if (!r.ok) throw new ApiError(result.code, result.message);
  return result;
}
interface Challenge {
  challenge_id: string;
}

export const api = {
  register: (name: string, email: string, password: string) =>
    request<Challenge>("auth/register", "POST", { name, email, password }),
  verify: (challenge_id: string, code: string) =>
    request<Account>("auth/verify", "POST", { challenge_id, code }),
  forgot: (email: string) =>
    request<Challenge>("auth/password/forgot", "POST", { email }),
  reset: (challenge_id: string, code: string, new_password: string) =>
    request<void>("auth/password/reset", "POST", {
      challenge_id,
      code,
      new_password,
    }),
  google: (credential: string) =>
    request<Account>("auth/google", "POST", { credential }),
  login: (email: string, password: string) =>
    request<Account>("auth/login", "POST", { email, password }),
  logout: () => request<void>("auth/logout", "POST"),
  reserve: (id: number, label: string) =>
    request<Hold>("workshops/" + id + "/holds", "POST", { seat_label: label }),
  release: (id: string) => request<void>("holds/" + id, "DELETE"),
  cancel: (id: string) => request<void>("bookings/" + id, "DELETE"),
  async confirm(id: string) {
    const send = () => request<Booking>("holds/" + id + "/confirm", "POST");
    try {
      return await send();
    } catch (err) {
      if (err instanceof ApiError && err.code !== "temporarily_unavailable")
        throw err;
      // The first response may have been lost after commit. Reuse the original ID.
      return send();
    }
  },
};

export async function snapshot(id: number) {
  const account = await request<Account>("auth/me").catch((err) => {
    if (err instanceof ApiError && err.code === "sign_in_required") return null;
    throw err;
  });
  const [catalog, detail, holds, bookings] = await Promise.all([
    id ? [] : request<Summary[]>("workshops"),
    id ? request<Detail>("workshops/" + id) : null,
    account ? request<Hold[]>("me/holds") : [],
    account ? request<Booking[]>("me/bookings") : [],
  ]);
  return {
    account,
    catalog,
    detail,
    holds,
    bookings,
    received: performance.now(),
  };
}
export type Snapshot = Awaited<ReturnType<typeof snapshot>>;
