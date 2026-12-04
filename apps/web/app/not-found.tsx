import Link from "next/link";
import { COPY } from "@/lib/copy";

export default function NotFound() {
  return (
    <div className="notfound">
      <div className="eyebrow">{COPY.notFound.eyebrow}</div>
      <h1 className="display">Nothing to read <em>here.</em></h1>
      <p className="sub">{COPY.notFound.body}</p>
      <div className="head-actions" style={{ marginTop: 18 }}>
        <Link href="/search" className="btn btn-primary">Browse stocks and ETFs</Link>
        <Link href="/" className="btn">Back to overview</Link>
      </div>
    </div>
  );
}
