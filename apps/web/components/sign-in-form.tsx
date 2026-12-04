"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

export function SignInForm({ nextPath }: { nextPath: string }) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setPending(true);
    setError(null);
    try {
      const response = await fetch("/api/session", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ mode: "demo" }),
      });
      if (!response.ok) {
        setError("The demo session could not be created. Try again.");
        setPending(false);
        return;
      }
      router.replace(nextPath);
      router.refresh();
    } catch {
      setError("The demo session could not be created. Check that the app is still running.");
      setPending(false);
    }
  }

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
    >
      <button type="submit" className="btn btn-primary auth-submit" disabled={pending}>
        {pending ? "Opening workspace…" : "Enter the demo workspace"}
      </button>
      {error ? (
        <p className="auth-error" role="alert">{error}</p>
      ) : null}
    </form>
  );
}
