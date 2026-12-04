"use client";

import { useEffect, useState } from "react";
import { marketStatus } from "@/lib/market-clock.mjs";

export function MarketClock() {
  const [state, setState] = useState(() => marketStatus());

  useEffect(() => {
    const id = window.setInterval(() => setState(marketStatus()), 30_000);
    return () => window.clearInterval(id);
  }, []);

  const title =
    state.status === "open" || state.status === "premarket" || state.status === "afterhours"
      ? `NYSE ${state.label.toLowerCase()} · ${state.detail} · ${state.etTime}`
      : `NYSE closed · ${state.detail} · ${state.etTime}`;

  return (
    <span
      className={`clock ${state.status === "open" ? "open" : state.status === "premarket" ? "premarket" : "closed"}`}
      title={title}
    >
      <span className="ring" aria-hidden="true" />
      <span>
        <b>{state.label}</b> · {state.etTime}
      </span>
      <span className="visually-hidden">
        {state.detail}. {state.calendarCovered ? "" : "Calendar covers 2026-2027 only."}
      </span>
    </span>
  );
}
