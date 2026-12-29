import { ApiError } from "./errors";
import type { Move, Outcome, PastRun, Report, StepEvent } from "./types";

/** What the public copy's server answers for an idea and its answers so far. It keeps none of it. */
export type Played = { move: Move; report: Report; steps: StepEvent[] };
export type Play = (idea: string, answers: string[]) => Promise<Played>;
export type Holder = Pick<Storage, "getItem" | "setItem" | "removeItem">;

type Kept = { id: string; idea: string; answers: string[]; report: Report; steps: StepEvent[] };

export const KEY = "ig-kept-v1";
export const MOST = 30;

const NOT_HERE = "That idea is not kept in this browser.";
const BAD_NUMBER = "Check the number: it must be a whole number, zero or more.";

function readable(value: unknown): value is Kept {
  const run = value as Kept | null;
  return (
    typeof run?.id === "string" && typeof run.idea === "string" && Array.isArray(run.answers) && Array.isArray(run.steps) &&
    typeof run.report === "object" && run.report !== null && Array.isArray(run.report.turns)
  );
}

/**
 * The person's own ideas on the public copy. The server there has nowhere to keep a run, so the browser holds the
 * idea and every answer and sends all of them each time. Nobody else's ideas can be listed, because none are stored.
 */
export function keptRuns(storage: Holder | null, play: Play, newId: () => string) {
  // What is used when the browser will not store anything: the list then lasts until the page is closed.
  let session: Kept[] = [];
  let lasting = storage !== null;

  function all(): Kept[] {
    if (!lasting) return session;
    try {
      const stored: unknown = JSON.parse(storage!.getItem(KEY) ?? "[]");
      return Array.isArray(stored) ? stored.filter(readable) : [];
    } catch (error) {
      // Unreadable text means an empty list. A browser that refuses the read is not keeping anything.
      if (!(error instanceof SyntaxError)) lasting = false;
      return lasting ? [] : session;
    }
  }

  function put(runs: Kept[]): void {
    session = runs.slice(0, MOST);
    if (!lasting) return;
    try {
      storage!.setItem(KEY, JSON.stringify(session));
    } catch {
      lasting = false;
    }
  }

  function need(id: string): Kept {
    const run = all().find((kept) => kept.id === id);
    if (!run) throw new ApiError(NOT_HERE, 404);
    return run;
  }

  function change(id: string, to: Kept): void {
    put(all().map((kept) => (kept.id === id ? to : kept)));
  }

  /** Play the idea with these answers and keep what comes back. Nothing is kept if the site does not answer. */
  async function replay(run: Kept, answers: string[]): Promise<Move> {
    const played = await play(run.idea, answers);
    // Each play is a new run to the server. Here it stays the same idea, started on the same day.
    change(run.id, { ...run, answers, steps: played.steps, report: { ...played.report, id: run.id, created_at: run.report.created_at, result: run.report.result } });
    return { ...played.move, run: run.id };
  }

  return {
    async start({ idea }: { idea: string }): Promise<Move> {
      const played = await play(idea, []);
      const id = newId();
      put([{ id, idea, answers: [], steps: played.steps, report: { ...played.report, id } }, ...all()]);
      return { ...played.move, run: id };
    },

    async next(id: string): Promise<Move> {
      const run = need(id);
      return replay(run, run.answers);
    },

    async answer(id: string, text: string): Promise<Move> {
      const run = need(id);
      return replay(run, [...run.answers, text]);
    },

    async run(id: string): Promise<Report> {
      return need(id).report;
    },

    async result(id: string, number: number): Promise<{ number: number; outcome: Outcome }> {
      const run = need(id);
      const test = run.report.test;
      if (run.report.status !== "done" || !test) throw new ApiError("This report has no test yet.", 409);
      if (!Number.isInteger(number) || number < 0 || number > 1_000_000) throw new ApiError(BAD_NUMBER, 422);
      if (test.out_of && number > test.out_of) {
        throw new ApiError(`The test counts out of ${test.out_of}, so the number can be at most ${test.out_of}.`, 422);
      }
      // The same rule as outcome() in the server's smalltest.py. Change both together.
      const outcome: Outcome = number < test.stop_below ? "Stop" : "Continue";
      change(id, { ...run, report: { ...run.report, result: { number, outcome } } });
      return { number, outcome };
    },

    async runs(): Promise<PastRun[]> {
      return all().map(({ report }) => ({
        id: report.id, created_at: report.created_at, mode: report.mode, status: report.status, idea: report.idea,
        verdict: report.verdict, result_outcome: report.result.outcome,
      }));
    },

    steps(id: string): { steps: StepEvent[]; status: string } | null {
      const run = all().find((kept) => kept.id === id);
      return run ? { steps: run.steps, status: run.report.status } : null;
    },

    /** False when the browser stores nothing, so the list is gone when the page is closed. */
    lasting(): boolean {
      all();
      return lasting;
    },

    clear(): void {
      session = [];
      try {
        storage?.removeItem(KEY);
      } catch {
        // A browser that stores nothing has nothing to remove.
      }
    },
  };
}
