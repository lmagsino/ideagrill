import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { reportText } from "./reportText";
import type { Example } from "./types";

const saved = JSON.parse(readFileSync(new URL("../../examples/idea-tester.json", import.meta.url), "utf-8")) as Example;
const text = reportText(saved.report);

describe("the report as plain text", () => {
  it("leads with the verdict, the reason and the test", () => {
    expect(text).toContain("VERDICT: Change it first.");
    expect(text).toContain(saved.report.reason as string);
    expect(text.indexOf("THE ONE TEST")).toBeLessThan(text.indexOf("WHY THIS VERDICT"));
    expect(text).toContain("Spend at most: ₱0 of your ₱5,000");
    expect(text).toContain("By: Tue 12 Jan 2027");
    expect(text).toContain("Stop if: fewer than 3 of the 10 ask to run their own idea. Continue at 3 or more.");
  });

  it("keeps every shown card's quote next to its full link", () => {
    for (const card of [...saved.report.cards.for, ...saved.report.cards.against]) {
      expect(text).toContain(`[${card.n}]`);
      expect(text).toContain(card.quote);
      expect(text).toContain(card.url);
    }
    for (const card of saved.report.cards.other) expect(text).toContain(card.url);
  });

  it("labels guesses as having no source and says there is no score", () => {
    expect(text).toContain("GUESSES (no source, so not evidence)");
    for (const guess of saved.report.guesses) expect(text).toContain(guess);
    expect(text).toContain("No score. No prediction.");
    expect(text).not.toMatch(/\d+\s*(\/|out of)\s*100/);
  });

  it("says what the report does not know", () => {
    expect(text).toContain("WHAT THIS REPORT DOES NOT KNOW");
    for (const unknown of saved.report.unknowns) expect(text).toContain(unknown);
  });
});
