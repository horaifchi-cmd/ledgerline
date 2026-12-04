"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { CommandPalette } from "@/components/command-palette";
import { MarketClock } from "@/components/market-clock";
import { BrandMark, IconChevron, IconSearch } from "@/components/icons";
import type { Instrument } from "@/lib/types";
import { COPY } from "@/lib/copy";

function sectionFor(pathname: string) {
  if (pathname.startsWith("/analysis/")) return "Analysis";
  if (pathname.startsWith("/search")) return "Search";
  if (pathname.startsWith("/analyses")) return "Analyses";
  if (pathname.startsWith("/history")) return "History";
  if (pathname.startsWith("/settings/billing")) return "Billing";
  if (pathname.startsWith("/settings")) return "Settings";
  return "Overview";
}

export function TopBar({ instruments }: { instruments: Instrument[] }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);

  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      const typing =
        target instanceof HTMLInputElement ||
        target instanceof HTMLTextAreaElement ||
        target instanceof HTMLSelectElement ||
        Boolean(target?.isContentEditable);

      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setOpen((value) => !value);
      } else if (event.key === "/" && !typing && !event.metaKey && !event.ctrlKey && !event.altKey) {
        event.preventDefault();
        setOpen(true);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  return (
    <>
      <header className="topbar">
        <Link href="/" className="brand mobile-only" aria-label="Ledgerline home">
          <BrandMark size={24} />
          <span className="brand-word">Ledger<i>line</i></span>
        </Link>

        <div className="crumbs desktop-only" aria-label="Breadcrumb">
          <span>Workspace</span>
          <IconChevron size={11} />
          <b>{sectionFor(pathname)}</b>
        </div>

        <div className="topbar-spacer" />

        <span className="topbar-clock desktop-only">
          <MarketClock />
        </span>

        <span className="status-chip" title={COPY.data.chipTitle}>
          <span className="dot" aria-hidden="true" />
          {COPY.data.chip}
        </span>

        <button
          type="button"
          className="search-trigger"
          onClick={() => setOpen(true)}
          aria-haspopup="dialog"
          aria-label="Search instruments"
        >
          <IconSearch size={14} />
          <span>Search instruments</span>
          <span className="kbd">⌘K</span>
        </button>
      </header>

      <CommandPalette open={open} onClose={() => setOpen(false)} instruments={instruments} />
    </>
  );
}