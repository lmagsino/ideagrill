import { describe, expect, it } from "vitest";
import { fitSize } from "./fit";

const ROOT_PX = 16;
const PAGE_HEIGHT_PX = 979;

// A stand-in for the paper copy: text reflows, so its height goes down as it gets wider.
function paperOf(area: number) {
  const style = { width: "" };
  return { style, getBoundingClientRect: () => ({ height: area / parseFloat(style.width) }) } as unknown as HTMLElement;
}

// The area of a report that fills a given share of the page at the usual print size.
function areaFilling(share: number) {
  const scale = ROOT_PX / 10.5;
  return 718 * scale * PAGE_HEIGHT_PX * scale * share;
}

describe("fitting the printed report on one page", () => {
  it("keeps the usual size when the report already fits", () => {
    expect(fitSize(paperOf(areaFilling(0.8)), ROOT_PX)).toBe(10.5);
  });

  it("makes the text smaller when the report is a little too long", () => {
    const size = fitSize(paperOf(areaFilling(1.15)), ROOT_PX);
    expect(size).not.toBeNull();
    expect(size!).toBeLessThan(10.5);
    expect(size!).toBeGreaterThanOrEqual(9);
  });

  it("gives up rather than print unreadably small text", () => {
    expect(fitSize(paperOf(areaFilling(2)), ROOT_PX)).toBeNull();
  });
});
