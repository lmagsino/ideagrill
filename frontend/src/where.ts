/**
 * What the page says about where an idea goes and where it is kept.
 * The public copy sends the idea to a site, so the sentences that are true on one computer are false there.
 */

const FINE: Record<string, string> = {
  rules: "No AI is used. Nothing leaves this computer unless you open one of the search links at the end.",
  fake: "Scripted test run. Nothing is sent anywhere and nothing is researched.",
  demo: "",
};
const FINE_AI = "Your idea goes to an AI service and becomes web searches, so leave out secrets.";
const FINE_PUBLIC =
  "No AI is used. Your idea and answers are sent to this site, which reads them with fixed rules and does not store them. Your list stays in this browser.";

export function finePrint(mode: string, isPublic: boolean): string {
  return isPublic ? FINE_PUBLIC : (FINE[mode] ?? FINE_AI);
}

export function listTitle(isPublic: boolean, lasting: boolean): string {
  if (!isPublic) return "Your ideas · kept on this computer";
  return lasting ? "Your ideas · kept in this browser" : "Your ideas · until you close this page";
}

export function noAiNote(isPublic: boolean): string {
  const rules = "The questions and comments come from fixed rules, not from an AI";
  return isPublic
    ? `${rules}, and nothing is looked up. This is the public copy. Its server keeps nothing: your ideas stay in this browser.`
    : `${rules}, and the app looks nothing up itself. After the questions you can paste a reply from an AI chat you already use. The app then checks its quotes.`;
}

export function notConnected(onThisComputer: boolean): string {
  return onThisComputer
    ? "The app's server did not answer. Start it, then reload this page."
    : "The site did not answer. Check your connection, then reload this page.";
}

/** Where the whole app can be had, for a visitor to the public copy. */
export const FULL_APP = "https://github.com/lmagsino/ideagrill";
