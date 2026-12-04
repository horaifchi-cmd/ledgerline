import { errorMessage, LINK_MINUTES } from "../lib/sign-in-copy.mjs";

export type SignInState =
  | { status: "idle" }
  | { status: "sent"; email: string; minutes: number }
  | { status: "error"; code: string; email: string };

type Props = {
  nextPath: string;
  state: SignInState;
  urlError: string | null;
  demo: boolean;
  demoPending: boolean;
  pending: boolean;
  action?: (formData: FormData) => void;
  onDemo?: () => void;
};

/** Presentation only, so every state can be rendered and tested on its own. */
export function SignInView({ nextPath, state, urlError, demo, demoPending, pending, action, onDemo }: Props) {
  const query = nextPath === "/" ? "" : `?next=${encodeURIComponent(nextPath)}`;
  const error = errorMessage(state.status === "error" ? state.code : urlError);

  return (
    <div className="auth-card">
      <div className="kicker">Your workspace</div>
      <h2 id="auth-heading">{state.status === "sent" ? "Almost there." : "Sign in to Ledgerline."}</h2>

      {state.status === "sent" ? (
        <div role="status">
          <p>Check your inbox. The link expires in {state.minutes || LINK_MINUTES} minutes.</p>
          <p className="auth-sent-to">{state.email}</p>
          <a className="btn auth-submit" href={`/sign-in${query}`}>Use a different email</a>
        </div>
      ) : (
        <>
          {error ? (
            <p className="auth-error" role="alert" id="auth-error">{error}</p>
          ) : null}
          <a className="btn auth-submit auth-google" href={`/v1/auth/google/start${query}`}>
            <span className="auth-google-mark" aria-hidden="true">G</span>
            Continue with Google
          </a>
          <div className="auth-hr">or</div>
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
              {pending ? "Sending…" : "Email me a sign-in link"}
            </button>
          </form>
        </>
      )}

      <p className="auth-note">
        Research tool · not investment advice
        <br />
        <a href="/terms">Terms</a> · <a href="/privacy">Privacy</a>
      </p>
      {demo ? (
        <button type="button" className="auth-demo" onClick={onDemo} disabled={demoPending}>
          {demoPending ? "Opening the demo…" : "Try the demo"}
        </button>
      ) : null}
    </div>
  );
}
