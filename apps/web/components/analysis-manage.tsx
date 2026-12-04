"use client";

import { useActionState, useEffect, useRef, useState } from "react";

import {
  addAnalysisNoteAction,
  deleteAnalysisAction,
  regenerateAnalysisAction,
  renameAnalysisAction,
  restoreAnalysisAction,
} from "@/app/actions";
import { ANALYSIS_TIMEFRAMES } from "@/lib/constants";
import type { Depth, SaveState, Timeframe } from "@/lib/types";
import { IconArrow, IconCheck, IconLock } from "@/components/icons";

const INITIAL: SaveState = { status: "idle" };
const DEPTHS: readonly Depth[] = ["basic", "deep", "advanced"];

function Status({ state }: { state: SaveState }) {
  if (state.status === "idle") return null;
  return (
    <p className={"form-status " + (state.status === "success" ? "is-ok" : "is-error")} role="status">
      {state.status === "success" ? <IconCheck size={12} /> : null}
      {state.message}
    </p>
  );
}

export function RenameAnalysisForm({ analysisId, title }: { analysisId: string; title: string }) {
  const [state, action, pending] = useActionState(renameAnalysisAction, INITIAL);
  return (
    <form action={action} className="manage-form">
      <input type="hidden" name="analysisId" value={analysisId} />
      <label className="field-label" htmlFor="analysis-title">Workspace title</label>
      <div className="manage-inline">
        <input
          id="analysis-title"
          name="title"
          defaultValue={title}
          maxLength={120}
          required
          aria-invalid={state.errors?.title ? true : undefined}
          aria-describedby={state.errors?.title ? "analysis-title-error" : "analysis-title-hint"}
        />
        <button type="submit" className="btn btn-sm" disabled={pending}>{pending ? "Saving…" : "Save title"}</button>
      </div>
      {state.errors?.title ? <p className="field-error" id="analysis-title-error">{state.errors.title}</p> : null}
      <p className="field-note" id="analysis-title-hint">A display label only. The instrument, timeframe, depth, and report hashes are not renamed.</p>
      <Status state={state} />
    </form>
  );
}

export function DeleteAnalysisForm({ analysisId }: { analysisId: string }) {
  const [state, action, pending] = useActionState(deleteAnalysisAction, INITIAL);
  return (
    <form
      action={action}
      className="manage-danger"
      onSubmit={(event) => {
        if (!window.confirm("Move this analysis to trash? You can restore it from History.")) {
          event.preventDefault();
        }
      }}
    >
      <input type="hidden" name="analysisId" value={analysisId} />
      <div>
        <strong>Move to trash</strong>
        <p>Hidden from history by default. Stored versions and evidence are retained.</p>
      </div>
      <button type="submit" className="btn btn-sm danger" disabled={pending}>{pending ? "Moving…" : "Move to trash"}</button>
      <Status state={state} />
    </form>
  );
}

export function RestoreAnalysisForm({
  analysisId,
  compact = false,
}: {
  analysisId: string;
  compact?: boolean;
}) {
  const [state, action, pending] = useActionState(restoreAnalysisAction, INITIAL);
  return (
    <form action={action} className={compact ? "restore-compact" : "manage-restore"}>
      <input type="hidden" name="analysisId" value={analysisId} />
      <button type="submit" className="btn btn-sm" disabled={pending}>
        {pending ? "Restoring…" : "Restore"}
      </button>
      {state.status !== "idle" ? (
        <span className={"inline-status " + (state.status === "success" ? "is-ok" : "is-error")} role="status">
          {state.message}
        </span>
      ) : null}
    </form>
  );
}

export function RegenerateAnalysisForm({
  analysisId,
  timeframe,
  depth,
  canUseAdvanced = false,
}: {
  analysisId: string;
  timeframe: Timeframe;
  depth: Depth;
  canUseAdvanced?: boolean;
}) {
  const [state, action, pending] = useActionState(regenerateAnalysisAction, INITIAL);
  const [key, setKey] = useState("");
  useEffect(() => {
    setKey(crypto.randomUUID());
  }, []);
  useEffect(() => {
    if (state.status === "success") setKey(crypto.randomUUID());
  }, [state]);
  return (
    <form action={action} className="manage-form">
      <input type="hidden" name="analysisId" value={analysisId} />
      <input type="hidden" name="idempotencyKey" value={key} />
      <label className="field-label">Regenerate under new settings</label>
      <div className="regen-fields">
        <label>
          <span className="sr-label">Timeframe</span>
          <select name="timeframe" defaultValue={timeframe}>
            {ANALYSIS_TIMEFRAMES.map((item) => <option key={item} value={item}>{item}</option>)}
          </select>
        </label>
        <label>
          <span className="sr-label">Depth</span>
          <select name="depth" defaultValue={depth}>
            {DEPTHS.map((item) => (
              <option key={item} value={item} disabled={item === "advanced" && !canUseAdvanced}>
                {item === "advanced" && !canUseAdvanced ? "advanced · Elite" : item}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" className="btn btn-primary btn-sm" disabled={pending || key.length === 0}>
          {pending ? "Regenerating…" : "Regenerate"} <IconArrow size={12} />
        </button>
      </div>
      <p className="field-note">
        Appends a new version and charges once. Previous versions stay immutable and comparable.
      </p>
      <Status state={state} />
    </form>
  );
}

export function AnalysisNoteForm({ analysisId }: { analysisId: string }) {
  const [state, action, pending] = useActionState(addAnalysisNoteAction, INITIAL);
  const formRef = useRef<HTMLFormElement | null>(null);
  useEffect(() => {
    if (state.status === "success") formRef.current?.reset();
  }, [state]);
  return (
    <form action={action} className="note-form" ref={formRef}>
      <input type="hidden" name="analysisId" value={analysisId} />
      <label className="field-label" htmlFor="note-body">Add an annotation</label>
      <textarea
        id="note-body"
        name="body"
        maxLength={2000}
        required
        placeholder="Record a thesis change, a level to watch, or why this version matters."
        aria-invalid={state.errors?.body ? true : undefined}
        aria-describedby={state.errors?.body ? "note-error" : "note-hint"}
      />
      <div className="note-actions">
        <button type="submit" className="btn btn-sm" disabled={pending}>{pending ? "Saving…" : "Save note"}</button>
        <span className="field-note" id="note-hint">
          <IconLock size={10} /> Attached to the latest stored version. Not visible to other accounts.
        </span>
      </div>
      {state.errors?.body ? <p className="field-error" id="note-error">{state.errors.body}</p> : null}
      <Status state={state} />
    </form>
  );
}
