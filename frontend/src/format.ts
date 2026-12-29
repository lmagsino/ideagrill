const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// Dates are read as plain calendar days. Going through the reader's time zone can move a date by one day.
function utc(iso: string): Date {
  const [year, month, day] = iso.slice(0, 10).split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day));
}

export function shortDay(iso: string): string {
  const date = utc(iso);
  return `${DAYS[date.getUTCDay()]} ${date.getUTCDate()} ${MONTHS[date.getUTCMonth()]}`;
}

export function fullDate(iso: string): string {
  const date = utc(iso);
  return `${date.getUTCDate()} ${MONTHS[date.getUTCMonth()]} ${date.getUTCFullYear()}`;
}

export function daysBetween(from: string, to: string): number {
  return Math.round((utc(to).getTime() - utc(from).getTime()) / 86_400_000);
}

export function money(amount: number, currency: string): string {
  const sign = currency === "PHP" ? "₱" : currency === "USD" ? "$" : `${currency} `;
  const digits = Number.isInteger(amount) ? 0 : 2;
  return sign + amount.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

/** What the test may cost. A free test shows no currency, because the person was never asked for one. */
export function spendLimit(maxCost: number, currency: string, budget: number): { big: string; small: string } {
  if (maxCost <= 0) return { big: "Nothing", small: "it costs only your time" };
  return { big: money(maxCost, currency), small: budget > 0 ? `of your ${money(budget, currency)}` : "and no more" };
}

export function usd(cost: number): string {
  return `US$${cost.toFixed(2)}`;
}

/** The address if it is a plain web address, otherwise nothing. Anything else is never made into a link. */
export function safeUrl(url: string | null | undefined): string | null {
  return typeof url === "string" && /^https?:\/\/[^\s]+$/.test(url) ? url : null;
}

export function sourceLabel(url: string): string {
  try {
    const parsed = new URL(url);
    const host = parsed.hostname.replace(/^www\./, "");
    const rest = (parsed.pathname === "/" ? "" : parsed.pathname) + parsed.search;
    return host + rest;
  } catch {
    return url;
  }
}

export function numbers(cards: number[]): string {
  return [...cards].sort((a, b) => a - b).join(", ");
}

export type Tone = "up" | "down" | "mid";

export function standing(value: string | null): { label: string; tone: Tone } {
  const text = value || "not found";
  const tone: Tone = text === "supported" ? "up" : text === "contradicted" ? "down" : "mid";
  return { label: text.charAt(0).toUpperCase() + text.slice(1), tone };
}

export function stopRule(plan: { measure: string; stop_below: number; out_of: number | null }): { big: string; small: string } {
  const group = plan.out_of ? `of the ${plan.out_of} ` : "";
  return { big: `fewer than ${plan.stop_below}`, small: `${group}${plan.measure}${plan.measure.endsWith("…") ? "" : "."} Continue at ${plan.stop_below} or more.` };
}

export function seconds(ms: number): string {
  const total = Math.round(ms / 1000);
  return total < 60 ? `${total} s` : `${Math.floor(total / 60)} min ${total % 60} s`;
}

export const TOPICS: Record<string, string> = {
  who: "Who it is for",
  now: "Today",
  pays: "Signs",
  smallest: "Smallest piece",
  why_you: "What you bring",
};

/** Text cut to fit, at a word where it can, with a mark showing it was cut. */
export function brief(text: string, max: number): string {
  if (text.length <= max) return text;
  const room = text.slice(0, max - 1);
  const gap = /\s/.test(text[max - 1]) ? room.length : room.lastIndexOf(" ");
  return (gap > max / 2 ? room.slice(0, gap) : room).replace(/[\s.,;:]+$/, "") + "…";
}
