import { describe, expect, it } from "vitest";

import { addDays, etaAnchorHhmm, formatHhmm, istDateStr, mondayOf } from "./time";

describe("time helpers", () => {
  it("formats and calculates calendar dates in IST", () => {
    expect(istDateStr(new Date("2026-12-17T20:00:00.000Z"))).toBe("2026-12-18");
    expect(mondayOf("2026-12-20")).toBe("2026-12-14");
    expect(addDays("2026-12-30", 3)).toBe("2027-01-02");
  });

  it("formats 24-hour times and preserves invalid input", () => {
    expect(formatHhmm("00:05")).toBe("12:05 AM");
    expect(formatHhmm("19:30")).toBe("7:30 PM");
    expect(formatHhmm("not-a-time")).toBe("not-a-time");
  });

  it("recovers ETA start times across midnight and rejects invalid values", () => {
    expect(etaAnchorHhmm("00:20", 30)).toBe("23:50");
    expect(etaAnchorHhmm("19:30", 25)).toBe("19:05");
    expect(etaAnchorHhmm("24:00", 10)).toBeNull();
    expect(etaAnchorHhmm("19:30", -1)).toBeNull();
    expect(etaAnchorHhmm(null, 10)).toBeNull();
  });
});
