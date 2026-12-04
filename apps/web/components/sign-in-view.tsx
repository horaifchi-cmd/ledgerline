import { CODE_MINUTES, errorMessage, NOTICES } from "../lib/sign-in-copy.mjs";

export type SignInState =
  | { status: "idle" }
  | { status: "sent"; email: string; minutes: number }
  | { status: "error"; code: string; email: string };

export type CodeState = { error: string | null };

type Props = {
  nextPath: string;
  state: SignInState;
  urlError: string | null;
  demo: boolean;
  google: boolean;
  localDelivery: boolean;
  demoPending: boolean;
  pending: boolean;
  action?: (formData: FormData) => void;
  onDemo?: () => void;
  codeState?: CodeState;
  codePending?: boolean;
  codeAction?: (formData: FormData) => void;
};

/** Presentation only, so every state can be rendered and tested on its own. */
export function SignInView({ nextPath, state, urlError, demo, demoPending, pending, action, onDemo, codeState, codePending, codeAction, google, localDelivery }: Props) {
  const query = nextPath === "/" ? "" : `?next=${encodeURIComponent(nextPath)}`;
  const errorCode = state.status === "error" ? state.code : urlError;
  const error = errorMessage(errorCode);
  const notice = errorCode !== null && NOTICES.has(errorCode);
  const codeError = errorMessage(codeState?.error);

  return (
    <div className="auth-card">
      <h2 id="auth-heading">{state.status === "sent" ? "Enter your code" : "Sign in or create an account"}</h2>

      {state.status === "sent" ? (
        <div>
          <p role="status">Check your inbox. The code expires in {state.minutes || CODE_MINUTES} minutes.</p>
          <p className="auth-sent-to">{state.email}</p>
          {localDelivery ? (
            <p className="auth-notice">Local preview: no email is sent. The code is printed in the server window.</p>
          ) : null}
          {codeError ? (
            <p className="auth-error" role="alert" id="code-error">{codeError}</p>
          ) : null}
          <form action={codeAction}>
            <input type="hidden" name="email" value={state.email} />
            <input type="hidden" name="next" value={nextPath} />
            <label className="auth-label" htmlFor="code">6-digit code from the email</label>
            <input
              className="auth-input auth-code"
              id="code"
              name="code"
              inputMode="numeric"
              autoComplete="one-time-code"
              pattern="[0-9 ]{6,7}"
              maxLength={7}
              required
              aria-invalid={codeError ? true : undefined}
              aria-describedby={codeError ? "code-error" : undefined}
            />
            <button type="submit" className="btn btn-primary auth-submit" disabled={codePending}>
              {codePending ? "Checking…" : "Verify and sign in"}
            </button>
          </form>
          <a className="auth-again" href={`/sign-in${query}`}>Use a different email</a>
        </div>
      ) : (
        <>
          {error ? (
            <p className={notice ? "auth-notice" : "auth-error"} role={notice ? "status" : "alert"} id="auth-error">
              {error}
            </p>
          ) : null}
          {google ? (
            <>
              <a className="btn auth-submit auth-google" href={`/v1/auth/google/start${query}`}>
                <span className="auth-google-mark" aria-hidden="true">G</span>
                Continue with Google
              </a>
              <div className="auth-hr">or</div>
            </>
          ) : null}
          <form action={action}>
            <input type="hidden" name="next" value={nextPath} />
            <label className="auth-label" htmlFor="email">Email address</label>
            <input
              className="auth-input"
              id="email"
              name="email"
              type="email"
              autoComplete="email"
              maxLength={254}
              required
              placeholder="you@example.com"
              defaultValue={state.status === "error" ? state.email : ""}
              aria-invalid={state.status === "error" && state.code === "invalid_email" ? true : undefined}
              aria-describedby={error ? "auth-error" : undefined}
            />
            <button type="submit" className="btn btn-primary auth-submit" disabled={pending}>
              {pending ? "Sending…" : "Email me a sign-in code"}
            </button>
          </form>
        </>
      )}

      <p className="auth-note">
        Research tool · not investment advice
        <br />
        <a href="/tools/risk-calculator">Risk calculator</a> · <a href="/terms">Terms</a> · <a href="/privacy">Privacy</a> · <a href="/risk-disclaimer">Risks</a>
      </p>
      {demo ? (
        <button type="button" className="auth-demo" onClick={onDemo} disabled={demoPending}>
          {demoPending ? "Opening the demo…" : "Try the demo"}
        </button>
      ) : null}
    </div>
  );
}
