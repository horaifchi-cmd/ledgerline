"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { ApiError, deleteAccount } from "@/lib/api";
import { COPY } from "@/lib/copy";
import { getSession, SESSION_COOKIE } from "@/lib/session";

export type DeleteAccountState = { message: string };

export async function deleteAccountAction(_previous: DeleteAccountState, formData: FormData): Promise<DeleteAccountState> {
  if (!(await getSession())) redirect("/sign-in");
  try {
    await deleteAccount(String(formData.get("confirm") ?? ""));
  } catch (error) {
    const known = error instanceof ApiError && ["confirmation_mismatch", "demo_account"].includes(error.code);
    return { message: known ? error.message : COPY.deletion.failed };
  }
  (await cookies()).delete(SESSION_COOKIE);
  redirect("/sign-in?error=account_deleted");
}
