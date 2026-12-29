import { fullDate, numbers, shortDay, spendLimit, standing, stopRule } from "./format";
import type { Card, Cell, Report } from "./types";

function cell(value: Cell): string {
  return value.card ? `${value.text} [${value.card}]` : value.text;
}

function evidence(card: Card): string {
  return `[${card.n}] ${card.tag.toUpperCase()} · ${card.claim} “${card.quote}” ${card.url}`;
}

/** The report as plain text, for the Copy button. Same order as the printed page. */
export function reportText(report: Report): string {
  const out: string[] = [];
  const add = (...lines: string[]) => out.push(...lines);

  add(`IDEA GRILL REPORT · ${fullDate(report.created_at)}`, "No score. No prediction.", "", `Idea: ${report.idea}`, "");
  add(`VERDICT: ${report.verdict}.`, report.reason ?? "", "");

  add("WHAT THIS REPORT DOES NOT KNOW", ...report.unknowns.map((u) => `- ${u}`), ...report.notes.limits.map((l) => `- ${l}`), "");

  if (report.test) {
    const test = report.test;
    const rule = stopRule(test);
    add(`THE ONE TEST (aims at line ${test.aims_at}: ${test.aims_at_text})`);
    add(`Do this: ${test.do}`);
    const limit = spendLimit(test.max_cost, test.currency);
    add(test.max_cost > 0 ? `Spend at most: ${limit.big} ${limit.small}` : `Spend at most: nothing (${limit.small})`);
    add(`By: ${shortDay(test.by)} ${test.by.slice(0, 4)}`);
    add(`Stop if: ${rule.big} ${rule.small}`);
    if (report.notes.test_note) add(report.notes.test_note);
    if (report.result.outcome) add(`Result: ${report.result.number}. ${report.result.outcome}.`);
    add("");
  }

  add("WHY THIS VERDICT", ...report.checklist.map((item) => `[${item.yes ? "yes" : "no"}] ${item.text} (${item.ref})`), "");

  const all = [...report.cards.for, ...report.cards.against, ...report.cards.other];
  add("WHAT MUST BE TRUE");
  for (const line of report.assumptions) {
    const cards = numbers(all.filter((card) => card.line === line.n).map((card) => card.n));
    add(`${line.n}. ${line.text} — ${standing(line.standing).label}${cards ? ` (cards ${cards})` : ""}`);
  }
  add("");

  const lookups = report.notes.lookups ?? [];
  if (lookups.length) {
    add("LOOK IT UP YOURSELF (nothing was looked up for this report)", ...lookups.map((lookup) => `- ${lookup.label}: ${lookup.url}`), "");
    return out.join("\n").trim() + "\n";
  }

  if (report.field && (report.field.options.length || report.field.findings.length)) {
    add("THE FIELD");
    for (const option of report.field.options) {
      add(`- ${option.name}: ${cell(option.does)}. Price: ${cell(option.price)}. Main complaint: ${cell(option.complaint)}.`);
    }
    for (const finding of report.field.findings) add(`- ${finding.text} (cards ${numbers(finding.cards)})`);
    add("");
  }

  add(`EVIDENCE FOR · ${report.cards.for.length}`, ...report.cards.for.map(evidence), "");
  add(`EVIDENCE AGAINST · ${report.cards.against.length}`, ...report.cards.against.map(evidence), "");
  if (report.guesses.length) add("GUESSES (no source, so not evidence)", ...report.guesses.map((g) => `- ${g}`), "");
  const unread = report.notes.unread ?? [];
  if (unread.length) {
    add("NOT CHECKED (the page would not open, so these count as guesses)", ...unread.map((item) => `- ${item.claim} Look for "${item.quote}" at ${item.url}`), "");
  }
  if (report.cards.other.length) add("OTHER SOURCES", ...report.cards.other.map((card) => `[${card.n}] ${card.url}`), "");

  return out.join("\n").trim() + "\n";
}
