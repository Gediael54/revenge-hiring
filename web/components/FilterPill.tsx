"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

const WIDTH = 400;
const MARGIN = 14;
const PHONE = "(max-width: 767px)";

/**
 * Top of the list in page coordinates after a scroll. `anchor` is just under the pill (which a sticky bar keeps on
 * screen); `prev` is where the list was. A list that fits on screen under the pill follows it; a taller one stays put while the page
 * scrolls down to its end, then keeps its end at the bottom of the screen; going up it never sits below the pill.
 */
export function followTop(prev: number | null, anchor: number, height: number, scrollY: number, viewport: number): number {
  if (prev === null || anchor - scrollY + height + MARGIN <= viewport) return anchor;
  const endInView = scrollY + viewport - height - MARGIN;
  return Math.min(anchor, Math.max(prev, endInView));
}

type Place = { phone: false; top: number; left: number; width: number } | { phone: true; top: number | null };

/**
 * A filter pill and the list it opens (docs/ui-rules.md, rule 4): anchored under the pill, it closes on a click
 * outside, Esc and the ✕ of its content. On phones it is a sheet coming up from the bottom over a dimmed page.
 * The list is placed in page coordinates (not fixed), so a long list grows the page and the page's own scroll
 * reaches its end: no inner scrollbar. A phone sheet taller than the screen does the same.
 * The pill sits in a sticky bar, so on scroll the list is placed again ({@link followTop}): it never drifts below
 * the pill, and it only leaves the pill behind while a list taller than the screen scrolls to its end.
 */
export default function FilterPill({
  label,
  count = 0,
  open,
  onOpenChange,
  children,
  className = "",
}: {
  label: string;
  /** marked options: "Stack · 2", and the pill turns yellow */
  count?: number;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  children: React.ReactNode;
  className?: string;
}) {
  const pill = useRef<HTMLButtonElement>(null);
  const pop = useRef<HTMLDivElement>(null);
  const [place, setPlace] = useState<Place | null>(null);
  const lastTop = useRef<number | null>(null);

  useLayoutEffect(() => {
    lastTop.current = null;
    if (!open) return setPlace(null);
    const measure = () => {
      const phone = typeof window.matchMedia === "function" && window.matchMedia(PHONE).matches;
      if (phone) {
        // a sheet taller than the screen leaves the bottom edge and scrolls with the page
        const tall = pop.current!.offsetHeight > window.innerHeight;
        return setPlace({ phone: true, top: tall ? window.scrollY : null });
      }
      const r = pill.current!.getBoundingClientRect();
      const width = Math.min(WIDTH, window.innerWidth - 2 * MARGIN);
      const left = Math.max(MARGIN, Math.min(r.left, window.innerWidth - width - MARGIN));
      const top = followTop(lastTop.current, r.bottom + window.scrollY + 8, pop.current!.offsetHeight, window.scrollY, window.innerHeight);
      lastTop.current = top;
      setPlace({ phone: false, top, left: left + window.scrollX, width });
    };
    measure();
    window.addEventListener("resize", measure);
    window.addEventListener("scroll", measure, { passive: true });
    const watch = typeof ResizeObserver === "function" ? new ResizeObserver(measure) : null;
    if (watch && pop.current) watch.observe(pop.current);
    return () => {
      window.removeEventListener("resize", measure);
      window.removeEventListener("scroll", measure);
      watch?.disconnect();
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      onOpenChange(false);
      pill.current?.focus();
    };
    const onDown = (e: MouseEvent) => {
      const t = e.target as Node;
      if (!pill.current?.contains(t) && !pop.current?.contains(t)) onOpenChange(false);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onDown);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onDown);
    };
  }, [open, onOpenChange]);

  const style: React.CSSProperties | undefined = !place
    ? { visibility: "hidden" }
    : place.phone
      ? place.top === null
        ? undefined
        : { position: "absolute", top: place.top, bottom: "auto" }
      : { top: place.top, left: place.left, width: place.width };

  return (
    <>
      <button
        ref={pill}
        type="button"
        className={`pilula ${count ? "pilula-ativa" : ""} ${className}`}
        aria-expanded={open}
        aria-haspopup="dialog"
        onClick={() => onOpenChange(!open)}
      >
        {label}
        {count > 0 && <span> · {count}</span>}
        <svg width="12" height="12" viewBox="0 0 16 16" aria-hidden="true" className={open ? "rotate-180" : ""}>
          <path d="M3 6l5 5 5-5" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
      {open &&
        createPortal(
          <>
            {place?.phone && <div className="veu" aria-hidden="true" />}
            <div ref={pop} role="dialog" aria-label={label} className={place?.phone ? "folha" : "popover"} style={style}>
              {children}
            </div>
          </>,
          document.body,
        )}
    </>
  );
}
