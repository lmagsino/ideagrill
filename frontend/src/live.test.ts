import { describe, expect, it } from "vitest";
import { fold, start } from "./live";
import type { StepEvent } from "./types";

const card = { n: 5, side: "for", tag: "paid", line: 5, claim: "People paid.", quote: "more than $66,000", url: "https://example.org/a", domain: "example.org", title: "A page", page_age: "16 Oct 2023" };

function step(n: number, kind: string, label: string, data: StepEvent["data"] = null, searches = 0, cost = 0): StepEvent {
  return { n, kind, label, data, totals: { searches, cost } };
}

function run(steps: StepEvent[]) {
  return steps.reduce(fold, start());
}

describe("live steps", () => {
  it("shows what is happening now and clears it when the report is ready", () => {
    const during = run([step(1, "now", "Searching the web: who already does this")]);
    expect(during.now).toBe("Searching the web: who already does this");
    expect(during.rail).toEqual([]);
    const after = run([step(1, "now", "Weighing both sides"), step(2, "verdict", "Test it", { reason: "Because." }), step(3, "done", "Report ready")]);
    expect(after.now).toBe("");
    expect(after.verdict).toBe("Test it");
    expect(after.reason).toBe("Because.");
    expect(after.ended).toBe("done");
  });

  it("puts each card on its side as it arrives and keeps guesses apart", () => {
    const state = run([
      step(1, "search", "who pays for idea reports", null, 1, 0.01),
      step(2, "read", "example.org · 16 Oct 2023", { n: 1, url: "https://example.org/a" }, 1, 0.01),
      step(3, "card", card.claim, card, 1, 0.02),
      step(4, "card", "It exists.", { ...card, n: 6, side: "against", tag: "did" }, 1, 0.03),
      step(5, "card", "It is free.", { ...card, n: 7, side: "context", line: null }, 1, 0.04),
      step(6, "guess", "Others would use it.", { why: "no source" }, 1, 0.04),
    ]);
    expect(state.cards.map((c) => [c.n, c.side])).toEqual([[5, "for"], [6, "against"], [7, "context"]]);
    expect(state.guesses).toEqual(["Others would use it."]);
    expect(state.searches).toBe(1);
    expect(state.cost).toBeCloseTo(0.04);
    expect(state.rail.map((line) => line.key)).toEqual(["Search", "Read", "Card", "Card", "Card", "Guess"]);
    expect(state.rail[2].text).toBe("5 · for · example.org");
  });

  it("ignores a step it has already seen, so a dropped connection cannot double a card", () => {
    const once = step(3, "card", card.claim, card);
    const state = run([once, once, step(2, "guess", "late and old")]);
    expect(state.cards).toHaveLength(1);
    expect(state.guesses).toEqual([]);
  });

  it("leaves the questions out of the research log but still counts what they cost", () => {
    const state = run([step(1, "ask", "Who?", null, 0, 0.01), step(2, "review", "Read the answer", null, 0, 0.02), step(3, "brief", "Wrote the plain brief", null, 0, 0.05)]);
    expect(state.rail.map((line) => line.key)).toEqual(["Brief"]);
    expect(state.cost).toBeCloseTo(0.05);
  });

  it("drops a card whose data is not a card", () => {
    const state = run([step(1, "card", "broken", { n: "x" }), step(2, "card", "no data")]);
    expect(state.cards).toEqual([]);
  });

  it("keeps limits, blocked pages and a stop visible", () => {
    const state = run([
      step(1, "blocked", "A page tried to give instructions. It was ignored.", { domain: "bad.example" }),
      step(2, "limit", "This report used all 10 searches."),
      step(3, "error", "The run stopped because the AI service did not answer as expected. You can start again."),
    ]);
    expect(state.blocked).toBe(1);
    expect(state.limits).toEqual(["This report used all 10 searches."]);
    expect(state.stopped).toContain("The run stopped");
    expect(state.ended).toBe("failed");
    expect(state.rail.map((line) => line.tone)).toEqual(["warn", "warn", "warn"]);
  });

  it("says plainly when nothing was looked up", () => {
    const live = run([step(1, "manual", "No AI is set up, so nothing was looked up.", { lookups: [] }), step(2, "verdict", "Test it", { reason: "r" }), step(3, "done", "Report ready")]);
    expect(live.manual).toBe(true);
    expect(live.rail[0]).toMatchObject({ key: "No AI", tone: "warn" });
    expect(run([step(1, "search", "a query")]).manual).toBe(false);
  });
});

describe("live steps of a pasted reply", () => {
  it("names the pages step and the pages that would not open in plain words", () => {
    const live = run([step(1, "pages", "Opened the pages your pasted reply names"), step(2, "unread", "1 claims could not be checked")]);
    expect(live.rail.map((line) => line.key)).toEqual(["Pages", "Not opened"]);
    expect(live.rail[1].tone).toBe("warn");
  });
});
