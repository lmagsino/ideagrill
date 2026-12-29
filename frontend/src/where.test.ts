import { describe, expect, it } from "vitest";
import { finePrint, listTitle, noAiNote, notConnected } from "./where";

describe("what the page says about where things go", () => {
  it("says nothing leaves the computer only where that is true", () => {
    expect(finePrint("rules", false)).toContain("Nothing leaves this computer");
    expect(finePrint("rules", true)).not.toContain("Nothing leaves");
    expect(finePrint("rules", true)).not.toContain("this computer");
  });

  it("tells a visitor to the public copy that the idea is sent, read by rules and not stored", () => {
    const said = finePrint("rules", true);
    expect(said).toContain("sent to this site");
    expect(said).toContain("fixed rules");
    expect(said).toContain("does not store");
    expect(said).toContain("No AI");
  });

  it("keeps the other copies' fine print as it was", () => {
    expect(finePrint("fake", false)).toBe("Scripted test run. Nothing is sent anywhere and nothing is researched.");
    expect(finePrint("demo", false)).toBe("");
    expect(finePrint("live", false)).toBe("Your idea goes to an AI service and becomes web searches, so leave out secrets.");
  });

  it("names where the list is kept", () => {
    expect(listTitle(false, true)).toBe("Your ideas · kept on this computer");
    expect(listTitle(true, true)).toBe("Your ideas · kept in this browser");
    expect(listTitle(true, false)).toBe("Your ideas · until you close this page");
  });

  it("offers the pasted reply only where it can be used", () => {
    expect(noAiNote(false)).toContain("paste a reply");
    expect(noAiNote(true)).not.toContain("paste");
    expect(noAiNote(true)).toContain("keeps nothing");
    for (const note of [noAiNote(false), noAiNote(true)]) expect(note).toContain("fixed rules, not from an AI");
  });

  it("does not tell a visitor to start a server they do not run", () => {
    expect(notConnected(true)).toContain("Start it");
    expect(notConnected(false)).not.toContain("Start it");
    expect(notConnected(false)).toContain("connection");
  });
});
