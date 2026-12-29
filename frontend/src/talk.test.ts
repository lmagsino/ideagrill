import { describe, expect, it } from "vitest";
import { applyMove, waitingOn } from "./talk";
import type { Turn } from "./types";

const asked: Turn = { n: 1, topic: "who", question: "Who has this problem?", answer: null, push: null, push_answer: null };

describe("the conversation", () => {
  it("knows which question is waiting", () => {
    expect(waitingOn([])).toBeNull();
    expect(waitingOn([asked])).toEqual({ n: 1, part: "answer" });
    expect(waitingOn([{ ...asked, answer: "everyone", push: "Name one." }])).toEqual({ n: 1, part: "push" });
    expect(waitingOn([{ ...asked, answer: "Dentists in Cebu" }])).toBeNull();
    expect(waitingOn([{ ...asked, answer: "everyone", push: "Name one.", push_answer: "Dentists" }])).toBeNull();
  });

  it("records a push under the same question", () => {
    const turns = applyMove([asked], "everyone", { run: "r", kind: "push", n: 1, of: 5, topic: "who", text: "Name one." });
    expect(turns).toEqual([{ ...asked, answer: "everyone", push: "Name one." }]);
  });

  it("records the answer and opens the next question", () => {
    const turns = applyMove([asked], "Dentists in Cebu", { run: "r", kind: "ask", n: 2, of: 5, topic: "now", text: "What do they do today?" });
    expect(turns.map((t) => [t.n, t.answer])).toEqual([[1, "Dentists in Cebu"], [2, null]]);
    expect(turns[1].question).toBe("What do they do today?");
  });

  it("records the second answer after a push and moves on", () => {
    const pushed: Turn = { ...asked, answer: "everyone", push: "Name one." };
    const turns = applyMove([pushed], "Dentists", { run: "r", kind: "research" });
    expect(turns).toEqual([{ ...pushed, push_answer: "Dentists" }]);
  });

  it("does not change the list it was given", () => {
    const before = [asked];
    applyMove(before, "x", { run: "r", kind: "research" });
    expect(before[0].answer).toBeNull();
  });
});
