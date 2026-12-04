import type { ReactNode } from "react";

export function SampleBanner({ asOf }: { asOf: string }) {
  const time = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    timeZoneName: "short",
  }).format(new Date(asOf));

  return (
    <div className="sample-banner" role="note">
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
        <path d="M12 3.5 2.5 20h19L12 3.5Z" strokeLinejoin="round" />
        <path d="M12 10v4.5M12 17.2h.01" strokeLinecap="round" />
      </svg>
      <span>
        <b>Sample data.</b> Every price, level, and reading here is synthetic fixture data for
        interface development. <span className="sep">—</span> snapshot {time} <span className="sep">—</span>{" "}
        no licensed market feed is connected yet.
      </span>
    </div>
  );
}

export function Badge({
  children,
  tone,
  dot = false,
}: {
  children: ReactNode;
  tone?: "up" | "down" | "warn" | "accent";
  dot?: boolean;
}) {
  const cls = ["badge", tone].filter(Boolean).join(" ");
  return (
    <span className={cls}>
      {dot ? <span className="dot" aria-hidden="true" /> : null}
      {children}
    </span>
  );
}

export function Eyebrow({ children }: { children: ReactNode }) {
  return <div className="eyebrow">{children}</div>;
}
