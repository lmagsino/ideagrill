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
    expect(text).toContain("Spend at most: nothing (it costs only your time)");
    expect(text).not.toContain("of your");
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

  it("lists the searches to run yourself when nothing was looked up", () => {
    const lookups = [
      { angle: "rivals", label: "Who already does this", query: "idea tester alternatives", url: "https://duckduckgo.com/?q=idea+tester+alternatives" },
      { angle: "against", label: "Why it might fail", query: "idea tester failed", url: "https://duckduckgo.com/?q=idea+tester+failed" },
    ];
    const bare = { ...saved.report, field: null, guesses: [], cards: { for: [], against: [], other: [], more: 0 }, notes: { ...saved.report.notes, lookups } };
    const plain = reportText(bare);
    expect(plain).toContain("LOOK IT UP YOURSELF (nothing was looked up for this report)");
    expect(plain).toContain("- Who already does this: https://duckduckgo.com/?q=idea+tester+alternatives");
    expect(plain).toContain("- Why it might fail: https://duckduckgo.com/?q=idea+tester+failed");
    expect(plain).not.toContain("EVIDENCE FOR");
    expect(text).not.toContain("LOOK IT UP YOURSELF");
  });
});

describe("a report rebuilt from a pasted reply", () => {
  const unread = [{ claim: "A blogger says repair events build trust.", quote: "repair events build real trust", url: "https://walled.example.org/post" }];
  const pasted = reportText({ ...saved.report, mode: "pasted", notes: { ...saved.report.notes, unread } });

  it("lists what could not be checked, with the link and the words to look for", () => {
    expect(pasted).toContain("NOT CHECKED (the page would not open, so these count as guesses)");
    expect(pasted).toContain('- A blogger says repair events build trust. Look for "repair events build real trust" at https://walled.example.org/post');
  });

  it("says nothing about unchecked pages when every page opened", () => {
    expect(text).not.toContain("NOT CHECKED");
  });
});
