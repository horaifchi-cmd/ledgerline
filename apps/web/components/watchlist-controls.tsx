"use client";

import { useActionState, useTransition } from "react";
import { useFormStatus } from "react-dom";

import {
  reorderWatchlistAction,
  toggleWatchlistAction,
  type WatchlistState,
} from "@/app/actions";
import { IconArrow, IconCheck, IconX } from "@/components/icons";

const initial: WatchlistState = { status: "idle", message: "" };

function ToggleSubmit({ label, pendingLabel, primary = false }: { label: string; pendingLabel: string; primary?: boolean }) {
  const { pending } = useFormStatus();
  return (
    <button
      type="submit"
      className={"btn btn-sm" + (primary ? " btn-primary" : "")}
      disabled={pending}
      aria-busy={pending}
    >
      {pending ? pendingLabel : label}
    </button>
  );
}

export function WatchlistToggle({
  symbol,
  inWatchlist,
  primary = false,
  compact = false,
}: {
  symbol: string;
  inWatchlist: boolean;
  primary?: boolean;
  compact?: boolean;
}) {
  const [state, formAction] = useActionState(toggleWatchlistAction, initial);
  const remove = inWatchlist;

  return (
    <form action={formAction} className="watchlist-toggle">
      <input type="hidden" name="symbol" value={symbol} />
      <input type="hidden" name="intent" value={remove ? "remove" : "add"} />
      {compact && remove ? (
        <CompactRemove symbol={symbol} />
      ) : (
        <ToggleSubmit
          label={remove ? "In watchlist" : "Add to watchlist"}
          pendingLabel={remove ? "Removing…" : "Adding…"}
          primary={primary && !remove}
        />
      )}
      {state.status !== "idle" ? (
        <span
          className={"inline-status " + (state.status === "error" ? "is-error" : "is-ok")}
          role="status"
        >
          {state.status === "error" ? <IconX size={12} /> : <IconCheck size={12} />}
          {state.message}
        </span>
      ) : null}
    </form>
  );
}

function CompactRemove({ symbol }: { symbol: string }) {
  const { pending } = useFormStatus();
  return (
    <button
      type="submit"
      className="icon-btn"
      disabled={pending}
      aria-label={`Remove ${symbol} from watchlist`}
      title={`Remove ${symbol} from watchlist`}
    >
      <IconX size={13} />
    </button>
  );
}

function MoveButton({
  symbols,
  index,
  direction,
}: {
  symbols: string[];
  index: number;
  direction: -1 | 1;
}) {
  const [pending, start] = useTransition();
  const target = index + direction;
  const disabled = target < 0 || target >= symbols.length || pending;

  return (
    <button
      type="button"
      className="icon-btn"
      disabled={disabled}
      aria-label={direction < 0 ? "Move up in watchlist" : "Move down in watchlist"}
      title={direction < 0 ? "Move up" : "Move down"}
      onClick={() => {
        const next = [...symbols];
        [next[index], next[target]] = [next[target], next[index]];
        start(async () => {
          await reorderWatchlistAction(next);
        });
      }}
    >
      <span style={{ display: "inline-block", transform: `rotate(${direction < 0 ? -90 : 90}deg)` }}>
        <IconArrow size={13} />
      </span>
    </button>
  );
}

export function WatchlistMover({ symbols, index }: { symbols: string[]; index: number }) {
  return (
    <span className="mover">
      <MoveButton symbols={symbols} index={index} direction={-1} />
      <MoveButton symbols={symbols} index={index} direction={1} />
    </span>
  );
}
