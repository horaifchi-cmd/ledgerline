"use client";

import { useActionState } from "react";

import { deleteAccountAction } from "@/app/(app)/settings/actions";
import { COPY } from "@/lib/copy";

export function DeleteAccount({ email }: { email: string }) {
  const [state, action, pending] = useActionState(deleteAccountAction, { message: "" });
  return (
    <details className="delete-account">
      <summary>{COPY.deletion.button}</summary>
      <p>{COPY.deletion.removes}</p>
      <p>{COPY.deletion.keeps}</p>
      <form action={action}>
        <label htmlFor="delete-confirm">{COPY.deletion.confirmLabel(email)}</label>
        <input id="delete-confirm" name="confirm" type="email" autoComplete="off" required />
        <button type="submit" className="btn delete-submit" disabled={pending}>
          {pending ? COPY.deletion.working : COPY.deletion.confirmButton}
        </button>
        {state.message ? <p className="delete-error" role="alert">{state.message}</p> : null}
      </form>
    </details>
  );
}
