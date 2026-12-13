import { useEffect, useRef, useState } from "react";
import { ArrowRight, X } from "lucide-react";
import { api, ApiError } from "./api";
import { GoogleSignIn } from "./GoogleSignIn";

const screens = {
  login: ["Sign in to SlotSync", "Sign in"],
  register: ["Create your account", "Send verification code"],
  verify: ["Check your email", "Verify email"],
  forgot: ["Forgot password?", "Send reset code"],
  reset: ["Choose a new password", "Reset password"],
} as const;
type Screen = keyof typeof screens;

function masked(email: string) {
  const [user, host] = email.split("@");
  return user.slice(0, 1) + "•••@" + host;
}

export function AccountDialog({ close }: { close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [screen, setScreen] = useState<Screen>("login");
  const [title, action] = screens[screen];
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [challenge, setChallenge] = useState("");
  const [code, setCode] = useState("");
  const [issued, setIssued] = useState(0);
  const [elapsed, setElapsed] = useState(0);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const submitting = useRef(false);

  const checking = screen === "verify" || screen === "reset";
  const newPassword = screen === "register" || screen === "reset";
  const expired = elapsed >= 300;
  const remaining = 300 - elapsed;
  const cooldown = Math.max(0, 60 - elapsed);

  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  useEffect(() => {
    dialog.current?.querySelector<HTMLInputElement>("input")?.focus();
  }, [screen, challenge]);
  useEffect(() => {
    if (!checking) return;
    const interval = window.setInterval(
      () => setElapsed(Math.floor((performance.now() - issued) / 1000)),
      500,
    );
    return () => window.clearInterval(interval);
  }, [checking, issued]);

  function go(next: Screen, message = "") {
    setError("");
    setNotice(message);
    setPassword("");
    setCode("");
    setChallenge("");
    setScreen(next);
  }

  async function run(task: () => Promise<void>) {
    if (submitting.current) return;
    submitting.current = true;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await task();
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Couldn’t reach SlotSync. Check your connection and try again.",
      );
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }

  async function sendCode() {
    const signup = screen === "register" || screen === "verify";
    const pending = signup
      ? await api.register(name.trim(), email.trim(), password)
      : await api.forgot(email.trim());
    setIssued(performance.now());
    setElapsed(0);
    setChallenge(pending.challenge_id);
    setCode("");
    if (checking)
      setNotice("Use the newest code. Any previous code has expired.");
    setScreen(signup ? "verify" : "reset");
  }

  async function submit() {
    switch (screen) {
      case "register":
      case "forgot":
        return sendCode();
      case "verify":
        await api.verify(challenge, code);
        break;
      case "reset":
        await api.reset(challenge, code, password);
        go("login", "Password reset. Sign in with your new password.");
        return;
      case "login":
        await api.login(email.trim(), password);
        break;
    }
    close();
  }

  return (
    <dialog
      ref={dialog}
      aria-labelledby="account-title"
      onCancel={(e) => {
        if (busy) e.preventDefault();
        else close();
      }}
    >
      <button
        className="close"
        type="button"
        aria-label="Close"
        disabled={busy}
        onClick={close}
      >
        <X />
      </button>
      <img src="/mark.svg" alt="" width="44" />
      <h2 id="account-title">{title}</h2>
      {screen === "login" && (
        <>
          <p>Use your workshop account to reserve a seat.</p>
          <GoogleSignIn
            disabled={busy}
            signIn={(credential) =>
              run(async () => {
                await api.google(credential);
                close();
              })
            }
          />
        </>
      )}
      {screen === "register" && (
        <p>We’ll send a six-digit code to verify your email.</p>
      )}
      {screen === "forgot" && (
        <p>
          Enter your account email. If you signed up with Google, use Google to
          sign in.
        </p>
      )}
      {checking && (
        <p className="destination">
          {screen === "verify"
            ? "Enter the six digits sent to "
            : "If this account uses a password, check your email at "}
          <b>{masked(email)}</b>.
        </p>
      )}
      <form
        key={screen}
        aria-busy={busy}
        onSubmit={(e) => {
          e.preventDefault();
          void run(submit);
        }}
      >
        {notice && (
          <p className="account-notice" role="status">
            {notice}
          </p>
        )}
        {screen === "register" && (
          <label>
            Name
            <input
              name="name"
              autoComplete="name"
              maxLength={100}
              required
              pattern=".*\S.*"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </label>
        )}
        {!checking && (
          <label>
            Email address
            <input
              name="email"
              autoComplete="email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
        )}
        {checking && (
          <>
            <label>
              {screen === "verify" ? "Verification code" : "Reset code"}
              <input
                className="otp"
                required
                type="text"
                name="code"
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={6}
                pattern="[0-9]{6}"
                value={code}
                onChange={(e) => setCode(e.target.value.replace(/[^0-9]/g, ""))}
              />
            </label>
            {expired ? (
              <p role="status">This code expired. Request a new one.</p>
            ) : (
              <p className="account-hint" role="timer">
                Code expires in {Math.floor(remaining / 60)}:
                {String(remaining % 60).padStart(2, "0")}
              </p>
            )}
          </>
        )}
        {(newPassword || screen === "login") && (
          <>
            <label>
              {screen === "reset" ? "New password" : "Password"}
              <input
                required
                type="password"
                name="password"
                minLength={newPassword ? 12 : 1}
                maxLength={128}
                autoComplete={newPassword ? "new-password" : "current-password"}
                aria-describedby={newPassword ? "pw-help" : undefined}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </label>
            {newPassword && (
              <p id="pw-help" className="account-hint">
                Use 12–128 characters.
              </p>
            )}
          </>
        )}
        {error && <p role="alert">{error}</p>}
        <button
          className="primary"
          type="submit"
          disabled={busy || (checking && expired)}
        >
          {busy ? "Please wait…" : action}
          <ArrowRight />
        </button>
      </form>
      <div className="account-actions">
        {screen === "login" ? (
          <>
            <button disabled={busy} onClick={() => go("register")}>
              Create account
            </button>
            <button disabled={busy} onClick={() => go("forgot")}>
              Forgot password?
            </button>
          </>
        ) : checking ? (
          <>
            <button
              disabled={busy || cooldown > 0}
              onClick={() => run(sendCode)}
            >
              Resend code{cooldown > 0 ? " (" + cooldown + "s)" : ""}
            </button>
            <button
              disabled={busy}
              onClick={() => go(screen === "verify" ? "register" : "forgot")}
            >
              Change email
            </button>
          </>
        ) : null}
        {screen !== "login" && (
          <button disabled={busy} onClick={() => go("login")}>
            Back to sign in
          </button>
        )}
      </div>
    </dialog>
  );
}
