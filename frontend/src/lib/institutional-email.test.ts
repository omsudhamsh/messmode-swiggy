import { describe, expect, it } from "vitest";

import {
  INSTITUTIONAL_EMAIL_ERROR_MESSAGE,
  INVALID_EMAIL_MESSAGE,
  validateInstitutionalEmail,
} from "./institutional-email";

describe("validateInstitutionalEmail", () => {
  it("accepts college addresses under either allowed academic suffix", () => {
    expect(validateInstitutionalEmail("aarav@cmrcet.ac.in")).toMatchObject({ valid: true });
    expect(validateInstitutionalEmail("aarav@cmrcet.edu.in")).toMatchObject({ valid: true });
  });

  it("accepts institution subdomains and normalizes case and surrounding whitespace", () => {
    expect(validateInstitutionalEmail("  Aarav@Dept.College.AC.IN  ")).toEqual({
      valid: true,
      normalizedEmail: "aarav@dept.college.ac.in",
      error: null,
    });
  });

  it.each([
    "student@gmail.com",
    "student@outlook.com",
    "student@hotmail.com",
    "student@protonmail.com",
    "student@zohomail.in",
    "student@yahoo.com",
    "student@icloud.com",
    "student@mail.example",
  ])("rejects personal or non-academic provider address %s", (email) => {
    expect(validateInstitutionalEmail(email)).toEqual({
      valid: false,
      normalizedEmail: null,
      error: INSTITUTIONAL_EMAIL_ERROR_MESSAGE,
    });
  });

  it.each([
    "student",
    "student@@college.ac.in",
    "@college.ac.in",
    "student@",
    "student..name@college.ac.in",
    "student@-college.ac.in",
    "student@college-.ac.in",
    "student name@college.ac.in",
  ])("rejects malformed email %s", (email) => {
    expect(validateInstitutionalEmail(email)).toEqual({
      valid: false,
      normalizedEmail: null,
      error: INVALID_EMAIL_MESSAGE,
    });
  });

  it("does not mistake a lookalike suffix for an institutional domain", () => {
    expect(validateInstitutionalEmail("student@college.ac.in.example").valid).toBe(false);
  });
});
