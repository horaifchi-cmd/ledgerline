import Link from "next/link";

export default function NotFound() {
  return (
    <div className="notfound">
      <div className="eyebrow">404 · not in the universe</div>
      <h1 className="display">Nothing to read <em>here.</em></h1>
      <p className="sub">
        That page or instrument is not part of this fixture build. Coverage is eight US-listed
        names, stocks and ETFs only.
      </p>
      <div className="head-actions" style={{ marginTop: 18 }}>
        <Link href="/search" className="btn btn-primary">Browse the universe</Link>
        <Link href="/" className="btn">Back to overview</Link>
      </div>
    </div>
  );
}
