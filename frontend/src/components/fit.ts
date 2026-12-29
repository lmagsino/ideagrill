import { type RefObject, useLayoutEffect, useState } from "react";

// The box that fits both common papers inside 10 mm margins: A4's width (the narrower) and Letter's height (the shorter).
const PAGE_WIDTH_MM = 190;
const PAGE_HEIGHT_MM = 259;
const PX_PER_MM = 96 / 25.4;
const USUAL = 10.5;
// Below this the small print is too small to read.
const SMALLEST = 9;
const STEP = 0.25;
// Screen and paper can break a line in slightly different places. This leaves room for one or two extra lines.
const SPARE_PX = 24;

/** The largest print text size, in px, at which the paper copy fits one page. Null when even the smallest does not. */
export function fitSize(paper: HTMLElement, rootPx: number): number | null {
  for (let size = USUAL; size >= SMALLEST; size -= STEP) {
    // On screen the copy is laid out at the screen's text size, so it is made wider by the same ratio.
    // Its shape then matches the printed page exactly, only larger.
    paper.style.width = `${(PAGE_WIDTH_MM * PX_PER_MM * rootPx) / size}px`;
    const printed = (paper.getBoundingClientRect().height * size) / rootPx;
    if (printed <= PAGE_HEIGHT_MM * PX_PER_MM - SPARE_PX) return size;
  }
  return null;
}

/**
 * Keeps the printed report on one page: measures the hidden paper copy and sets the print text size to fit.
 * Returns true when the report is too long even at the smallest size. The caller then draws the paper copy
 * tight (long passages cut), and it is measured again.
 */
export function usePrintFit(paper: RefObject<HTMLElement | null>, report: unknown): boolean {
  const [tooLong, setTooLong] = useState<unknown>(null);
  const tight = tooLong === report;
  useLayoutEffect(() => {
    const el = paper.current;
    if (!el) return;
    const root = document.documentElement;
    const size = fitSize(el, parseFloat(getComputedStyle(root).fontSize) || 16);
    if (size === null && !tight) {
      setTooLong(report);
      return;
    }
    root.style.setProperty("--print-size", `${size ?? SMALLEST}px`);
    return () => {
      root.style.removeProperty("--print-size");
    };
  }, [paper, report, tight]);
  return tight;
}
