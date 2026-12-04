"use client";

import { useActionState } from "react";
import { useFormStatus } from "react-dom";

import { saveProfileAction } from "@/app/actions";
import { IconCheck, IconInfo, IconX } from "@/components/icons";
import type { Depth, Profile, SaveState, Timeframe } from "@/lib/types";

const initial: SaveState = { status: "idle" };

const TIMEFRAMES: Array<{ value: Timeframe; label: string }> = [
  { value: "1D", label: "Daily · 1D" },
  { value: "4H", label: "4 hour · 4H" },
  { value: "1H", label: "1 hour · 1H" },
  { value: "30m", label: "30 minute · 30m" },
  { value: "15m", label: "15 minute · 15m" },
];

const DEPTHS: Array<{ value: Depth; label: string }> = [
  { value: "basic", label: "Basic · 1 credit" },
  { value: "deep", label: "Deep · 3 credits" },
  { value: "advanced", label: "Advanced · 8 credits" },
];

function Submit() {
  const { pending } = useFormStatus();
  return (
    <button type="submit" className="btn btn-primary btn-sm" disabled={pending} aria-busy={pending}>
      {pending ? "Saving…" : "Save preferences"}
    </button>
  );
}

function FieldError({ message }: { message?: string }) {
  return message ? <p className="field-error" role="alert">{message}</p> : null;
}

export function ProfileForm({
  profile,
  timezones,
  advancedDepth,
}: {
  profile: Profile;
  timezones: string[];
  advancedDepth: boolean;
}) {
  const [state, formAction] = useActionState(saveProfileAction, initial);
  const errors = state.errors ?? {};

  return (
    <form action={formAction} className="profile-form" noValidate>
      {state.status === "success" ? (
        <p className="form-status is-ok" role="status"><IconCheck size={13} /> {state.message}</p>
      ) : null}
      {state.status === "error" && state.message ? (
        <p className="form-status is-error" role="alert"><IconX size={13} /> {state.message}</p>
      ) : null}

      <div className="form-grid">
        <div className="field">
          <label className="field-label" htmlFor="timezone">Timezone</label>
          <select className="field-select" id="timezone" name="timezone" defaultValue={profile.timezone}>
            {timezones.map((zone) => <option key={zone} value={zone}>{zone.replaceAll("_", " ")}</option>)}
          </select>
          <FieldError message={errors.timezone} />
        </div>
        <div className="field">
          <label className="field-label" htmlFor="defaultTimeframe">Default timeframe</label>
          <select className="field-select" id="defaultTimeframe" name="defaultTimeframe" defaultValue={profile.defaultTimeframe}>
            {TIMEFRAMES.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
          </select>
          <FieldError message={errors.defaultTimeframe} />
        </div>
        <div className="field">
          <label className="field-label" htmlFor="defaultDepth">Default depth</label>
          <select className="field-select" id="defaultDepth" name="defaultDepth" defaultValue={profile.defaultDepth}>
            {DEPTHS.map((option) => (
              <option
                key={option.value}
                value={option.value}
                disabled={option.value === "advanced" && !advancedDepth}
              >
                {option.label}{option.value === "advanced" && !advancedDepth ? " · Elite" : ""}
              </option>
            ))}
          </select>
          <FieldError message={errors.defaultDepth} />
        </div>
        <div className="field">
          <label className="field-label" htmlFor="maxPositionPct">Max position (% of equity)</label>
          <input
            className="field-input"
            id="maxPositionPct"
            name="maxPositionPct"
            type="number"
            inputMode="decimal"
            min="0.1"
            max="100"
            step="0.1"
            defaultValue={profile.maxPositionPct}
            required
          />
          <FieldError message={errors.maxPositionPct} />
        </div>
        <div className="field">
          <label className="field-label" htmlFor="riskPerTrade">Risk per trade (USD)</label>
          <input
            className="field-input"
            id="riskPerTrade"
            name="riskPerTrade"
            type="number"
            inputMode="decimal"
            min="0.01"
            step="0.01"
            defaultValue={profile.riskPerTrade ?? ""}
            placeholder="No limit set"
          />
          <FieldError message={errors.riskPerTrade} />
          <p className="field-hint">Optional. Stored as a decimal; never used to size an order.</p>
        </div>
        <div className="field">
          <span className="field-label">Appearance</span>
          <p className="field-constant">Dark workspace · light documents</p>
          <p className="field-hint">Fixed in this phase; the hybrid is the product surface.</p>
        </div>
      </div>

      <div className="form-actions">
        <Submit />
        <span className="form-note"><IconInfo size={12} /> Changes apply to new analyses only.</span>
      </div>
    </form>
  );
}
