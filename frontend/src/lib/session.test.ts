import { describe, expect, it } from "vitest";

import { postLoginRoute } from "./session";

describe("postLoginRoute", () => {
  it("sends an already-onboarded student without a hostel back to hostel selection", () => {
    expect(
      postLoginRoute({
        onboarded: true,
        next_step: "home",
        user: { role: "student", college_id: "college-1", hostel_id: null },
      }),
    ).toBe("/onboarding/hostel");
  });

  it("sends an already-onboarded student without a college to college selection", () => {
    expect(
      postLoginRoute({
        onboarded: true,
        next_step: "home",
        user: { role: "student", college_id: null, hostel_id: null },
      }),
    ).toBe("/onboarding/college");
  });
});
