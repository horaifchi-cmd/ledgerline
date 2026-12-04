"use client";

import { useTransition } from "react";
import { useRouter } from "next/navigation";

import { BrandMark } from "@/components/icons";

export function ServiceUnavailable({ detail }: { detail?: string }) {
  const router = useRouter();
  const [pending, start] = useTransition();

  return (
    <main className="unavailable">
      <div className="unavailable-card surface-light">
        <BrandMark size={30} />
        <p className="eyebrow">Workspace API</p>
        <h1 className="display">Temporarily <em>unreachable.</em></h1>
        <p>
          The research workspace cannot reach its database, so it is not showing
          stale or invented numbers. Nothing was charged or changed.
        </p>
        {detail ? <p className="unavailable-detail mono">{detail}</p> : null}
        <div className="panel-actions">
          <button
            type="button"
            className="btn btn-primary"
            disabled={pending}
            onClick={() => start(() => router.refresh())}
          >
            {pending ? "Retrying…" : "Try again"}
          </button>
          <a className="btn" href="/sign-in">Sign in</a>
        </div>
        <p className="levels-note">
          Sample quotes are not a market feed. Research only, not investment advice.
        </p>
      </div>
    </main>
  );
}
