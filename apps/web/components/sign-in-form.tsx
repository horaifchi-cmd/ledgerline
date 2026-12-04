"use client";

import { useActionState, useState } from "react";
import { useRouter } from "next/navigation";

import { requestSignInLink, verifySignInCode } from "@/app/sign-in/actions";
import { SignInView, type SignInState } from "@/components/sign-in-view";

const IDLE: SignInState = { status: "idle" };

export function SignInForm({ nextPath, urlError, demo }: { nextPath: string; urlError: string | null; demo: boolean }) {
  const router = useRouter();
  const [state, action, pending] = useActionState(requestSignInLink, IDLE);
  const [codeState, codeAction, codePending] = useActionState(verifySignInCode, { error: null });
  const [demoPending, setDemoPending] = useState(false);
  const [demoFailed, setDemoFailed] = useState(false);

  async function openDemo() {
    setDemoPending(true);
    setDemoFailed(false);
    const response = await fetch("/api/session", { method: "POST" }).catch(() => null);
    if (!response?.ok) {
      setDemoFailed(true);
      setDemoPending(false);
      return;
    }
    router.replace(nextPath);
    router.refresh();
  }

  return (
    <SignInView
      nextPath={nextPath}
      state={state}
      urlError={demoFailed ? "demo_failed" : urlError}
      demo={demo}
      demoPending={demoPending}
      pending={pending}
      action={action}
      codeState={codeState}
      codeAction={codeAction}
      codePending={codePending}
      onDemo={() => void openDemo()}
    />
  );
}
