"use client";

import { useEffect } from "react";

import { BrandMark } from "@/components/icons";

export default function AppError({ error, reset }: { error: Error; reset: () => void }) {
  useEffect(() => {
    // The message is deliberately not rendered; server errors can carry internals.
    console.error("workspace render failed");
  }, [error]);

  return (
    <main className="unavailable">
      <div className="unavailable-card surface-light">
        <BrandMark size={30} />
        <p className="eyebrow">Workspace</p>
        <h1 className="display">That view <em>did not load.</em></h1>
        <p>
          The request failed before it could render. No analysis ran and no credits
          were charged.
        </p>
        <div className="panel-actions">
          <button type="button" className="btn btn-primary" onClick={reset}>Try again</button>
          <a className="btn" href="/">Return to overview</a>
        </div>
      </div>
    </main>
  );
}
