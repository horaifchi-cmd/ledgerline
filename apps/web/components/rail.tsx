"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { BrandMark, IconOverview, IconSearch, IconHistory, IconSettings, IconBilling, IconSignOut, IconChart } from "@/components/icons";
import type { Session } from "@/lib/session";
import type { Me, Usage } from "@/lib/types";

const NAV = [
  { href: "/", label: "Overview", icon: IconOverview, shortcut: "G O" },
  { href: "/search", label: "Search", icon: IconSearch, shortcut: "/" },
  { href: "/analyses", label: "Analyses", icon: IconChart, shortcut: "G A" },
  { href: "/history", label: "History", icon: IconHistory, shortcut: "G H" },
];

const SECONDARY = [
  { href: "/settings", label: "Settings", icon: IconSettings },
  { href: "/settings/billing", label: "Billing", icon: IconBilling },
];

function initials(email: string) {
  return email.slice(0, 2).toUpperCase();
}

function resetLabel(iso: string | undefined) {
  if (!iso) return "next period";
  return new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric" }).format(new Date(iso));
}

export function Rail({
  session,
  me,
  watchCount,
  usage,
}: {
  session: Session;
  me: Me | null;
  watchCount: number | null;
  usage: Usage | null;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const isActive = (href: string) => (href === "/" ? pathname === "/" : pathname.startsWith(href));
  const total = usage?.creditsTotal ?? 0;
  const used = usage?.creditsUsed ?? 0;
  const remaining = usage?.creditsRemaining ?? 0;
  const ratio = total > 0 ? Math.min(100, (used / total) * 100) : 0;
  const plan = me?.entitlements.plan ?? session.plan;

  async function signOut() {
    await fetch("/v1/auth/sign-out", { method: "POST" });
    router.replace("/sign-in");
    router.refresh();
  }

  return (
    <aside className="rail" aria-label="Primary">
      <Link href="/" className="brand" aria-label="Ledgerline home">
        <BrandMark />
        <span className="brand-word">
          Ledger<i>line</i>
        </span>
      </Link>
      <p className="rail-note">Research workspace</p>

      <nav className="nav">
        <p className="nav-label">Workspace</p>
        {NAV.map(({ href, label, icon: Icon, shortcut }) => (
          <Link
            key={href}
            href={href}
            className="nav-item"
            aria-current={isActive(href) ? "page" : undefined}
          >
            <Icon size={15} />
            <span>{label}</span>
            <span className="kbd" aria-hidden="true">{shortcut}</span>
          </Link>
        ))}
      </nav>

      <nav className="nav">
        <p className="nav-label">Account</p>
        {SECONDARY.map(({ href, label, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            className="nav-item"
            aria-current={pathname === href ? "page" : undefined}
          >
            <Icon size={15} />
            <span>{label}</span>
          </Link>
        ))}
      </nav>

      <div className="rail-spacer" />

      <div className="rail-card">
        <div className="meter-head">
          <span>Credits</span>
          <b className="num">{remaining} / {total}</b>
        </div>
        <div className="meter" role="img" aria-label={`${used} of ${total} monthly credits used`}>
          <span style={{ width: ratio + "%" }} />
        </div>
        <small>
          Resets {resetLabel(usage?.resetAt)} · deep runs cost 3 credits.
        </small>
        <div className="rail-usage">
          <span>{watchCount ?? "—"} watchlist names</span>
          <span>{usage?.analysesThisMonth ?? "—"} runs this month</span>
        </div>
      </div>

      <div className="user-chip">
        <span className="avatar">{initials(session.email)}</span>
        <span className="user-meta">
          <b>{me?.user.name ?? session.email}</b>
          <span>{plan} plan</span>
        </span>
        <button className="icon-btn" onClick={signOut} title="Sign out" aria-label="Sign out">
          <IconSignOut size={15} />
        </button>
      </div>
    </aside>
  );
}

const TABS = [
  { href: "/", label: "Home", icon: IconOverview },
  { href: "/search", label: "Search", icon: IconSearch },
  { href: "/analyses", label: "Analyses", icon: IconChart },
  { href: "/history", label: "History", icon: IconHistory },
  { href: "/settings", label: "Account", icon: IconSettings },
];

export function MobileTabs() {
  const pathname = usePathname();
  const isActive = (href: string) => (href === "/" ? pathname === "/" : pathname.startsWith(href));
  return (
    <nav className="tabs" aria-label="Primary">
      {TABS.map(({ href, label, icon: Icon }) => (
        <Link key={href} href={href} className="tab" aria-current={isActive(href) ? "page" : undefined}>
          <Icon size={18} />
          <span>{label}</span>
        </Link>
      ))}
    </nav>
  );
}
