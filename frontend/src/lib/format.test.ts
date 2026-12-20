import { describe, expect, it } from "vitest";

import { dietLabel, firstName, inr, initials, pluralize, rankLabel } from "./format";

describe("format helpers", () => {
  it("formats rupee amounts using Indian digit grouping", () => {
    expect(inr(125000)).toBe("₹1,25,000");
  });

  it("uses readable labels for known and unknown recommendation ranks", () => {
    expect(rankLabel("best_value")).toBe("Best value");
    expect(rankLabel("one_tap")).toBe("one tap");
  });

  it("handles whitespace and missing names when deriving profile labels", () => {
    expect(initials("  aarav   kumar reddy ")).toBe("AR");
    expect(initials("   ")).toBe("MM");
    expect(firstName("  Aarav Kumar ")).toBe("Aarav");
    expect(firstName("   ")).toBe("there");
  });

  it("pluralizes count labels and defaults unknown diets to any diet", () => {
    expect(pluralize(1, "meal")).toBe("1 meal");
    expect(pluralize(3, "meal")).toBe("3 meals");
    expect(pluralize(2, "person", "people")).toBe("2 people");
    expect(dietLabel("flexible")).toBe("Any diet");
  });
});
