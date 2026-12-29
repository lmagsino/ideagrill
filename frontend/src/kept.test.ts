import { describe, expect, it } from "vitest";
import { ApiError } from "./errors";
import { KEY, keptRuns, MOST, type Played } from "./kept";
import type { Report, StepEvent, Turn } from "./types";

const IDEA = "A weekend repair corner in my neighbourhood";
const QUESTIONS = ["Who is it for?", "What do they do today?"];
const STOP_BELOW = 3;
const OUT_OF = 10;

const step = (n: number, kind: string): StepEvent => ({ n, kind, label: kind, data: null, totals: { searches: 0, cost: 0 } });

/** Stands in for the site: it answers from what it is sent and remembers nothing. */
function site() {
  const sent: { idea: string; answers: string[] }[] = [];
  let down = false;
  let plays = 0;
  const play = async (idea: string, answers: string[]): Promise<Played> => {
    if (down) throw new ApiError("The site did not answer.", 0);
    sent.push({ idea, answers });
    plays += 1;
    const done = answers.length >= QUESTIONS.length;
    const turns: Turn[] = QUESTIONS.slice(0, Math.min(answers.length + 1, QUESTIONS.length)).map((question, at) => ({
      n: at + 1, topic: `t${at + 1}`, question, answer: answers[at] ?? null, push: null, push_answer: null,
    }));
    const report = {
      id: `server-${plays}`, created_at: `2026-12-${10 + plays}T09:00:00`, mode: "rules", status: done ? "done" : "grill", idea, turns,
      verdict: done ? "Test it" : null,
      test: done ? { stop_below: STOP_BELOW, out_of: OUT_OF } : null,
      result: { number: null, outcome: null },
    } as unknown as Report;
    const move = done
      ? ({ run: report.id, kind: "research" } as const)
      : ({ run: report.id, kind: "ask", n: answers.length + 1, of: QUESTIONS.length, topic: `t${answers.length + 1}`, text: QUESTIONS[answers.length] } as const);
    return { move, report, steps: done ? [step(1, "ask"), step(2, "ask"), step(3, "verdict"), step(4, "done")] : [step(1, "ask")] };
  };
  return { play, sent, fail: (now: boolean) => (down = now) };
}

function memory(start: Record<string, string> = {}) {
  const held = new Map(Object.entries(start));
  return {
    held,
    getItem: (key: string) => held.get(key) ?? null,
    setItem: (key: string, value: string) => void held.set(key, value),
    removeItem: (key: string) => void held.delete(key),
  };
}

function ids() {
  let n = 0;
  return () => `mine-${++n}`;
}

async function finished(runs: ReturnType<typeof keptRuns>) {
  const { run } = await runs.start({ idea: IDEA });
  await runs.answer(run, "The 40 households on my street");
  await runs.answer(run, "They throw the thing away");
  return run;
}

describe("ideas kept in the browser", () => {
  it("starts an idea under its own id and keeps the first question", async () => {
    const web = site();
    const runs = keptRuns(memory(), web.play, ids());
    const move = await runs.start({ idea: IDEA });
    expect(move).toMatchObject({ run: "mine-1", kind: "ask", n: 1, text: QUESTIONS[0] });
    expect(web.sent).toEqual([{ idea: IDEA, answers: [] }]);
    const report = await runs.run("mine-1");
    expect([report.id, report.status, report.turns.length]).toEqual(["mine-1", "grill", 1]);
  });

  it("sends every answer so far with each new one, because the site remembers none", async () => {
    const web = site();
    const runs = keptRuns(memory(), web.play, ids());
    const run = await finished(runs);
    expect(web.sent.map((s) => s.answers)).toEqual([[], ["The 40 households on my street"], ["The 40 households on my street", "They throw the thing away"]]);
    const report = await runs.run(run);
    expect([report.status, report.verdict, report.id]).toEqual(["done", "Test it", "mine-1"]);
  });

  it("keeps the day the idea was started, whatever day a later answer is sent", async () => {
    const runs = keptRuns(memory(), site().play, ids());
    const run = await finished(runs);
    expect((await runs.run(run)).created_at).toBe("2026-12-11T09:00:00");
  });

  it("keeps nothing new when the site does not answer, so the answer can be sent again", async () => {
    const web = site();
    const runs = keptRuns(memory(), web.play, ids());
    const { run } = await runs.start({ idea: IDEA });
    web.fail(true);
    await expect(runs.answer(run, "The 40 households on my street")).rejects.toThrow("The site did not answer.");
    expect((await runs.run(run)).turns[0].answer).toBeNull();
    web.fail(false);
    expect((await runs.answer(run, "The 40 households on my street")).kind).toBe("ask");
    expect(web.sent[web.sent.length - 1].answers).toEqual(["The 40 households on my street"]);
  });

  it("asks again for the move that is waiting, without adding an answer", async () => {
    const web = site();
    const runs = keptRuns(memory(), web.play, ids());
    const { run } = await runs.start({ idea: IDEA });
    expect(await runs.next(run)).toMatchObject({ run, kind: "ask", n: 1 });
    expect(web.sent[web.sent.length - 1].answers).toEqual([]);
  });

  it("lists the ideas newest first, in the shape the side list reads", async () => {
    const runs = keptRuns(memory(), site().play, ids());
    await finished(runs);
    await runs.start({ idea: "A second idea" });
    expect(await runs.runs()).toEqual([
      { id: "mine-2", created_at: "2026-12-14T09:00:00", mode: "rules", status: "grill", idea: "A second idea", verdict: null, result_outcome: null },
      { id: "mine-1", created_at: "2026-12-11T09:00:00", mode: "rules", status: "done", idea: IDEA, verdict: "Test it", result_outcome: null },
    ]);
  });

  it("is still there when the page is opened again", async () => {
    const storage = memory();
    const run = await finished(keptRuns(storage, site().play, ids()));
    const later = keptRuns(storage, site().play, ids());
    expect((await later.run(run)).verdict).toBe("Test it");
    expect((await later.runs()).map((r) => r.id)).toEqual([run]);
  });

  it("works for the length of a visit where the browser will not store anything", async () => {
    const refuses = { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("blocked"); }, removeItem: () => { throw new Error("blocked"); } };
    for (const storage of [refuses, null]) {
      const runs = keptRuns(storage, site().play, ids());
      const run = await finished(runs);
      expect((await runs.run(run)).status).toBe("done");
      expect(runs.lasting()).toBe(false);
    }
    expect(keptRuns(memory(), site().play, ids()).lasting()).toBe(true);
  });

  it("starts with an empty list when what is stored cannot be read", async () => {
    for (const stored of ["not json", "{}", JSON.stringify([{ id: 7 }, null, "x"])]) {
      const runs = keptRuns(memory({ [KEY]: stored }), site().play, ids());
      expect(await runs.runs()).toEqual([]);
    }
  });

  it("says so plainly when an idea is not kept in this browser", async () => {
    const runs = keptRuns(memory(), site().play, ids());
    const missing = await runs.run("someone-elses").catch((error: unknown) => error);
    expect(missing).toBeInstanceOf(ApiError);
    expect((missing as ApiError).status).toBe(404);
    expect((missing as ApiError).message).toBe("That idea is not kept in this browser.");
    await expect(runs.answer("someone-elses", "x")).rejects.toThrow("not kept in this browser");
  });

  it("hands back the steps of a finished idea, and nothing for one it does not hold", async () => {
    const runs = keptRuns(memory(), site().play, ids());
    const run = await finished(runs);
    expect(runs.steps(run)).toEqual({ status: "done", steps: [step(1, "ask"), step(2, "ask"), step(3, "verdict"), step(4, "done")] });
    expect(runs.steps("someone-elses")).toBeNull();
  });

  it("records a test result with the same rule as the app: below the stop number means stop", async () => {
    const storage = memory();
    const runs = keptRuns(storage, site().play, ids());
    const run = await finished(runs);
    expect(await runs.result(run, STOP_BELOW - 1)).toEqual({ number: STOP_BELOW - 1, outcome: "Stop" });
    expect(await runs.result(run, STOP_BELOW)).toEqual({ number: STOP_BELOW, outcome: "Continue" });
    expect((await keptRuns(storage, site().play, ids()).run(run)).result).toEqual({ number: STOP_BELOW, outcome: "Continue" });
    expect((await runs.runs())[0].result_outcome).toBe("Continue");
  });

  it("refuses a result that cannot be right, in the app's own words", async () => {
    const runs = keptRuns(memory(), site().play, ids());
    const run = await finished(runs);
    await expect(runs.result(run, OUT_OF + 1)).rejects.toThrow(`The test counts out of ${OUT_OF}, so the number can be at most ${OUT_OF}.`);
    for (const wrong of [-1, 2.5, Number.NaN, 1_000_001]) {
      await expect(runs.result(run, wrong)).rejects.toThrow("Check the number: it must be a whole number, zero or more.");
    }
    const { run: unfinished } = await runs.start({ idea: "A second idea" });
    await expect(runs.result(unfinished, 1)).rejects.toThrow("This report has no test yet.");
  });

  it("keeps only the newest ideas once there are too many", async () => {
    const runs = keptRuns(memory(), site().play, ids());
    for (let n = 0; n < MOST + 2; n += 1) await runs.start({ idea: `Idea number ${n}` });
    const list = await runs.runs();
    expect(list).toHaveLength(MOST);
    expect(list[0].idea).toBe(`Idea number ${MOST + 1}`);
    expect(list[list.length - 1].idea).toBe("Idea number 2");
  });

  it("forgets every idea when asked", async () => {
    const storage = memory();
    const runs = keptRuns(storage, site().play, ids());
    await finished(runs);
    runs.clear();
    expect(await runs.runs()).toEqual([]);
    expect(storage.held.has(KEY)).toBe(false);
  });
});
