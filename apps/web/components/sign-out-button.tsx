"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

export function SignOutButton({ className = "btn" }: { className?: string }) {
  const router = useRouter();
  const [pending, setPending] = useState(false);

  return (
    <button
      type="button"
      className={className}
      disabled={pending}
      onClick={async () => {
        setPending(true);
        await fetch("/api/session", { method: "DELETE" });
        router.replace("/sign-in");
        router.refresh();
      }}
    >
      {pending ? "Signing out…" : "Sign out"}
    </button>
  );
}
