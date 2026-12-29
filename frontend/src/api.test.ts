import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { StepEvent } from "./types";

const IDEA = "A weekend repair corner in my neighbourhood";
const STEPS: StepEvent[] = [
  { n: 1, kind: "ask", label: "Who is it for?", data: null, totals: { searches: 0, cost: 0 } },
  { n: 2, kind: "verdict", label: "Test it", data: null, totals: { searches: 0, cost: 0 } },
];

type Call = { path: string; body: unknown };

/** Stands in for the server. A public copy plays; a copy on one computer keeps runs. */
function serve(isPublic: boolean, calls: Call[], down = { status: false }) {
  return async (path: string, init?: { body?: string }) => {
    const body: unknown = init?.body ? JSON.parse(init.body) : undefined;
    calls.push({ path, body });
    if (path === "/api/status") {
      if (down.status) throw new TypeError("no network");
      return { ok: true, status: 200, json: async () => ({ mode: "rules", public: isPublic }) };
    }
    if (path === "/api/play") {
      const answers = (body as { answers: string[] }).answers;
      const done = answers.length > 0;
      return {
        ok: true, status: 200,
        json: async () => ({
          move: done ? { run: "theirs", kind: "research" } : { run: "theirs", kind: "ask", n: 1, of: 1, topic: "who", text: "Who is it for?" },
          report: { id: "theirs", created_at: "2026-12-29T09:00:00", mode: "rules", status: done ? "done" : "grill", idea: IDEA, turns: [], verdict: done ? "Test it" : null, test: null, result: { number: null, outcome: null } },
          steps: done ? STEPS : STEPS.slice(0, 1),
        }),
      };
    }
    if (path === "/api/runs" && body) return { ok: true, status: 200, json: async () => ({ run: "on-the-server", kind: "ask", n: 1, of: 5, topic: "who", text: "Who?" }) };
    if (path === "/api/runs") return { ok: true, status: 200, json: async () => [] };
    return { ok: false, status: 404, json: async () => ({ message: "Not found." }) };
  };
}

async function fresh(isPublic: boolean, down = { status: false }) {
  const calls: Call[] = [];
  vi.resetModules();
  vi.stubGlobal("fetch", serve(isPublic, calls, down));
  return { calls, ...(await import("./api")) };
}

const paths = (calls: Call[]) => calls.map((call) => call.path);

describe("which copy the page talks to", () => {
  beforeEach(() => vi.unstubAllGlobals());
  afterEach(() => vi.unstubAllGlobals());

  it("keeps runs on the server when the app runs on one computer", async () => {
    const { api, calls } = await fresh(false);
    await api.status();
    expect((await api.start({ idea: IDEA })).run).toBe("on-the-server");
    await api.runs();
    expect(paths(calls)).toEqual(["/api/status", "/api/runs", "/api/runs"]);
  });

  it("plays the idea and keeps it in the browser on the public copy", async () => {
    const { api, calls } = await fresh(true);
    await api.status();
    const move = await api.start({ idea: IDEA });
    expect(move.run).not.toBe("theirs");
    expect(calls[1]).toEqual({ path: "/api/play", body: { idea: IDEA, answers: [] } });
    expect((await api.runs()).map((run) => run.id)).toEqual([move.run]);
    expect((await api.run(move.run)).id).toBe(move.run);
    expect(paths(calls)).toEqual(["/api/status", "/api/play"]);
  });

  it("finds out which copy it is before the first call about a run, and asks only once", async () => {
    const { api, calls } = await fresh(true);
    const [missing] = await Promise.all([api.run("abc").catch((error: Error) => error.message), api.runs()]);
    expect(missing).toBe("That idea is not kept in this browser.");
    expect(paths(calls)).toEqual(["/api/status"]);
  });

  it("asks again after the server did not say which copy it is", async () => {
    const down = { status: true };
    const { api, calls } = await fresh(true, down);
    await expect(api.runs()).rejects.toThrow("did not answer");
    down.status = false;
    expect(await api.runs()).toEqual([]);
    expect(paths(calls)).toEqual(["/api/status", "/api/status"]);
  });

  it("gives each idea on the public copy an id of its own", async () => {
    const { api } = await fresh(true);
    const first = await api.start({ idea: IDEA });
    const second = await api.start({ idea: IDEA });
    expect(first.run).toMatch(/^[0-9a-f]{12}$/);
    expect(second.run).not.toBe(first.run);
  });

  it("hands over the kept steps on the public copy without opening a stream", async () => {
    const { api, streams, watch } = await fresh(true);
    const { run } = await api.start({ idea: IDEA });
    await api.answer(run, "The 40 households on my street");
    const seen: string[] = [];
    await new Promise<void>((done) => {
      watch(streams.run(run), { step: (step) => seen.push(step.kind), end: (status) => (seen.push(`end:${status}`), done()), lost: () => (seen.push("lost"), done()) });
    });
    expect(seen).toEqual(["ask", "verdict", "end:done"]);
  });

  it("stops handing steps over once the page has moved on", async () => {
    const { api, streams, watch } = await fresh(true);
    const { run } = await api.start({ idea: IDEA });
    const seen: string[] = [];
    const stop = watch(streams.run(run), { step: (step) => seen.push(step.kind), end: () => seen.push("end"), lost: () => seen.push("lost") });
    stop();
    await new Promise((later) => setTimeout(later, 5));
    expect(seen).toEqual([]);
  });

  it("follows a run on one computer, and any saved example, over a stream", async () => {
    const opened: string[] = [];
    class Stream {
      onerror: (() => void) | null = null;
      constructor(url: string) {
        opened.push(url);
      }
      addEventListener() {}
      close() {}
    }
    const local = await fresh(false);
    vi.stubGlobal("EventSource", Stream);
    const on = { step: () => undefined, end: () => undefined, lost: () => undefined };
    local.watch(local.streams.run("abc"), on)();
    await new Promise((later) => setTimeout(later, 5));
    const stopExample = local.watch(local.streams.example("repair-corner"), on);
    stopExample();
    expect(opened).toEqual(["/api/examples/repair-corner/stream"]);

    const again = await fresh(false);
    vi.stubGlobal("EventSource", Stream);
    again.watch(again.streams.run("abc"), on);
    await new Promise((later) => setTimeout(later, 5));
    expect(opened).toEqual(["/api/examples/repair-corner/stream", "/api/runs/abc/stream?after=0"]);
  });
});
