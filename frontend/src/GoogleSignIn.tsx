import { useEffect, useRef, useState } from "react";

interface IdentityClient {
  initialize(options: {
    client_id: string;
    callback: (result: { credential: string }) => void;
  }): void;
  renderButton(
    element: HTMLElement,
    options: { theme: string; size: string; text: string; width: number },
  ): void;
}

declare global {
  interface Window {
    google?: { accounts: { id: IdentityClient } };
  }
}


let loading: Promise<IdentityClient> | undefined;

function loadGoogle(): Promise<IdentityClient> {
  const existing = window.google?.accounts?.id;
  if (existing) return Promise.resolve(existing);
  if (!loading) {
    loading = new Promise<IdentityClient>((resolve, reject) => {
      const script = document.createElement("script");
      script.src = "https://accounts.google.com/gsi/client";
      script.async = true;
      const timeout = window.setTimeout(fail, 10000);
      function fail() {
        window.clearTimeout(timeout);
        script.remove();
        loading = undefined;
        reject(new Error("Google Sign-In unavailable"));
      }
      script.onerror = fail;
      script.onload = () => {
        const library = window.google?.accounts?.id;
        if (!library) return fail();
        window.clearTimeout(timeout);
        resolve(library);
      };
      document.head.appendChild(script);
    });
  }
  return loading;
}

export function GoogleSignIn({
  signIn,
  disabled,
}: {
  signIn: (credential: string) => void;
  disabled: boolean;
}) {
  const container = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);
  const [clientId, setClientId] = useState(import.meta.env.VITE_GOOGLE_CLIENT_ID?.trim() || "");
  useEffect(() => {
    if (!clientId) fetch("/public-config").then(r => r.ok ? r.json() : null).then(config => { if (config?.google_client_id) setClientId(config.google_client_id); }).catch(() => {});
  }, [clientId]);
  const submit = useRef(signIn);
  useEffect(() => {
    submit.current = signIn;
  }, [signIn]);
  useEffect(() => {
    const element = container.current;
    if (!element || !clientId) return;
    let active = true;
    loadGoogle()
      .then((google) => {
        if (!active) return;
        google.initialize({
          client_id: clientId,
          callback: ({ credential }) => {
            if (active && !element.inert) submit.current(credential);
          },
        });
        google.renderButton(element, {
          theme: "outline",
          size: "large",
          text: "continue_with",
          width: Math.min(400, element.clientWidth),
        });
      })
      .catch(() => {
        if (active) setFailed(true);
      });
    return () => {
      active = false;
      element.replaceChildren();
    };
  }, [clientId]);
  if (!clientId) return null;
  if (failed)
    return (
      <p role="status">
        Google Sign-In is unavailable. Try again later or use email.
      </p>
    );
  return <div className="google-login" ref={container} inert={disabled} />;
}
