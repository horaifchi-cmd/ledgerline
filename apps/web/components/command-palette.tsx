"use client";

import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { IconSearch, IconChevron } from "@/components/icons";
import { formatPrice, formatPercent } from "@/lib/format";
import type { Instrument } from "@/lib/types";

export function CommandPalette({
  open,
  onClose,
  instruments,
}: {
  open: boolean;
  onClose: () => void;
  instruments: Instrument[];
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const router = useRouter();

  const results = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = q
      ? instruments.filter(
          (i) => i.symbol.toLowerCase().includes(q) || i.name.toLowerCase().includes(q),
        )
      : instruments;
    return list.slice(0, 8);
  }, [query, instruments]);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open) {
      if (!dialog.open) dialog.showModal();
      setQuery("");
      setActive(0);
      requestAnimationFrame(() => inputRef.current?.focus());
    } else if (dialog.open) {
      dialog.close();
    }
  }, [open]);

  useEffect(() => {
    setActive(0);
  }, [query]);

  useEffect(() => {
    const option = listRef.current?.querySelector<HTMLElement>(`[data-index="${active}"]`);
    option?.scrollIntoView({ block: "nearest" });
  }, [active]);

  function go(symbol: string) {
    onClose();
    router.push(`/analysis/${symbol}`);
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive((i) => (results.length ? (i + 1) % results.length : 0));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((i) => (results.length ? (i - 1 + results.length) % results.length : 0));
    } else if (event.key === "Enter" && results[active]) {
      event.preventDefault();
      go(results[active].symbol);
    }
  }

  return (
    <dialog
      ref={ref}
      className="palette"
      onClose={onClose}
      onCancel={() => onClose()}
      onClick={(event) => {
        if (event.target === ref.current) onClose();
      }}
      aria-label="Search instruments"
    >
      <div className="palette-inner">
        <div className="palette-input">
          <IconSearch size={16} />
          <input
            ref={inputRef}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            onKeyDown={onKeyDown}
            placeholder="Search a ticker or company"
            aria-label="Search a ticker or company"
            role="combobox"
            aria-expanded="true"
            aria-controls="palette-results"
            aria-activedescendant={results[active] ? `palette-option-${results[active].symbol}` : undefined}
            autoComplete="off"
            spellCheck={false}
          />
          <span className="kbd">esc</span>
        </div>

        <ul className="palette-list" id="palette-results" role="listbox" ref={listRef}>
          {results.length === 0 ? (
            <li className="palette-empty" role="presentation">
              No fixture instrument matches “{query.trim()}”.
            </li>
          ) : (
            results.map((instrument, index) => (
              <li
                key={instrument.symbol}
                id={`palette-option-${instrument.symbol}`}
                role="option"
                aria-selected={index === active}
                data-index={index}
              >
                <div
                  className="palette-item"
                  onMouseEnter={() => setActive(index)}
                  onClick={() => go(instrument.symbol)}
                >
                  <span className="s">{instrument.symbol}</span>
                  <span className="n">{instrument.name}</span>
                  {instrument.price !== null && instrument.changePct !== null ? (
                    <>
                      <span className="num">{formatPrice(instrument.price)}</span>
                      <span className={`num ${instrument.changePct >= 0 ? "up" : "down"}`}>
                        {formatPercent(instrument.changePct)}
                      </span>
                    </>
                  ) : (
                    <span className="num muted">No quote</span>
                  )}
                  <IconChevron size={13} />
                </div>
              </li>
            ))
          )}
        </ul>

        {query.trim() === "" && results.length > 0 ? (
          <div className="palette-foot">
            <span>↑↓ navigate</span>
            <span>↵ open</span>
            <span>esc close</span>
            <span style={{ marginLeft: "auto" }}>
              <Link href="/search" onClick={onClose}>All instruments</Link>
            </span>
          </div>
        ) : null}
      </div>
    </dialog>
  );
}