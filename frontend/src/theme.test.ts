import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const source = readFileSync(new URL("../public/theme.js", import.meta.url), "utf-8");

type Setup = { search?: string; saved?: string | null; deviceIsDark?: boolean; storageBlocked?: boolean };

/** Runs the page's first script the way a browser would, and says which look it picked. */
function lookFor({ search = "", saved = null, deviceIsDark = false, storageBlocked = false }: Setup = {}): string | undefined {
  const root: { dataset: { theme?: string } } = { dataset: {} };
  const storage = {
    getItem: () => {
      if (storageBlocked) throw new Error("blocked");
      return saved;
    },
  };
  const matchMedia = () => ({ matches: deviceIsDark });
  new Function("location", "localStorage", "document", "matchMedia", source)({ search }, storage, { documentElement: root }, matchMedia);
  return root.dataset.theme;
}

describe("the look the page opens in", () => {
  it("is dark for a first visit, whatever the device is set to", () => {
    expect(lookFor({ deviceIsDark: false })).toBe("dark");
    expect(lookFor({ deviceIsDark: true })).toBe("dark");
  });

  it("is light for someone who chose light with the button", () => {
    expect(lookFor({ saved: "light" })).toBe("light");
    expect(lookFor({ saved: "light", deviceIsDark: true })).toBe("light");
    expect(lookFor({ saved: "dark" })).toBe("dark");
  });

  it("follows the address when it names a look, over the saved choice", () => {
    expect(lookFor({ search: "?theme=light" })).toBe("light");
    expect(lookFor({ search: "?theme=dark", saved: "light" })).toBe("dark");
  });

  it("is dark when the saved choice cannot be read or makes no sense", () => {
    expect(lookFor({ storageBlocked: true })).toBe("dark");
    expect(lookFor({ saved: "purple" })).toBe("dark");
    expect(lookFor({ search: "?theme=purple" })).toBe("dark");
  });
});
