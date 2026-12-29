import { describe, expect, it } from "vitest";
import { brief, daysBetween, fullDate, money, numbers, safeUrl, shortDay, sourceLabel, spendLimit, standing, stopRule, usd } from "./format";

describe("money", () => {
  it("writes pesos and dollars with their sign and other currencies with their code", () => {
    expect(money(5000, "PHP")).toBe("₱5,000");
    expect(money(0, "PHP")).toBe("₱0");
    expect(money(39, "USD")).toBe("$39");
    expect(money(12.5, "EUR")).toBe("EUR 12.50");
  });

  it("writes what a run cost in US dollars to the cent", () => {
    expect(usd(0.3149)).toBe("US$0.31");
    expect(usd(0)).toBe("US$0.00");
  });
});

describe("dates", () => {
  it("names the day without depending on the reader's language or time zone", () => {
    expect(shortDay("2027-01-12")).toBe("Tue 12 Jan");
    expect(fullDate("2026-12-29T09:00:00")).toBe("29 Dec 2026");
    expect(daysBetween("2026-12-29T23:59:00", "2027-01-12")).toBe(14);
  });
});

describe("links", () => {
  it("lets only web addresses become links", () => {
    expect(safeUrl("https://example.org/a?b=1")).toBe("https://example.org/a?b=1");
    expect(safeUrl("http://example.org")).toBe("http://example.org");
    expect(safeUrl("javascript:alert(1)")).toBeNull();
    expect(safeUrl("data:text/html,x")).toBeNull();
    expect(safeUrl(" https://example.org")).toBeNull();
    expect(safeUrl("")).toBeNull();
  });

  it("shortens an address for display without changing where it goes", () => {
    expect(sourceLabel("https://www.validatorai.com/faq")).toBe("validatorai.com/faq");
    expect(sourceLabel("https://news.ycombinator.com/item?id=44881440")).toBe("news.ycombinator.com/item?id=44881440");
    expect(sourceLabel("https://github.com/")).toBe("github.com");
  });
});

describe("report wording", () => {
  it("lists card numbers in order", () => {
    expect(numbers([10, 1])).toBe("1, 10");
    expect(numbers([])).toBe("");
  });

  it("marks where a line stands", () => {
    expect(standing("supported")).toEqual({ label: "Supported", tone: "up" });
    expect(standing("contradicted")).toEqual({ label: "Contradicted", tone: "down" });
    expect(standing("words only")).toEqual({ label: "Words only", tone: "mid" });
    expect(standing(null)).toEqual({ label: "Not found", tone: "mid" });
  });

  it("states the stop rule with and without a group size", () => {
    const plan = { measure: "ask to run their own idea", stop_below: 3, out_of: 10 };
    expect(stopRule(plan)).toEqual({ big: "fewer than 3", small: "of the 10 ask to run their own idea. Continue at 3 or more." });
    expect(stopRule({ ...plan, out_of: null }).small).toBe("ask to run their own idea. Continue at 3 or more.");
  });
});

describe("shortening for paper", () => {
  it("leaves short text alone", () => {
    expect(brief("Free forever.", 40)).toBe("Free forever.");
  });

  it("cuts long text at a word and marks the cut", () => {
    const cut = brief("People who run a small clinic say they lose bookings after hours.", 30);
    expect(cut).toBe("People who run a small clinic…");
    expect(cut.length).toBeLessThanOrEqual(30);
  });

  it("cuts a single long word rather than showing nothing", () => {
    expect(brief("a".repeat(50), 10)).toBe("a".repeat(9) + "…");
  });
});

describe("the stop rule after a cut", () => {
  it("does not put a full stop after the mark of a cut", () => {
    const rule = stopRule({ measure: "say they would pay for…", stop_below: 3, out_of: 10 });
    expect(rule.small).toBe("of the 10 say they would pay for… Continue at 3 or more.");
  });
});

describe("what the test may cost", () => {
  it("says a free test costs nothing, with no currency and no budget", () => {
    expect(spendLimit(0, "PHP", 0)).toEqual({ big: "Nothing", small: "it costs only your time" });
    expect(spendLimit(0, "PHP", 5000)).toEqual({ big: "Nothing", small: "it costs only your time" });
  });

  it("names the budget only when one was given", () => {
    expect(spendLimit(500, "PHP", 8000)).toEqual({ big: "₱500", small: "of your ₱8,000" });
    expect(spendLimit(500, "PHP", 0)).toEqual({ big: "₱500", small: "and no more" });
  });
});
