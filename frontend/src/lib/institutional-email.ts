export const ALLOWED_INSTITUTIONAL_EMAIL_SUFFIXES = [".ac.in", ".edu.in"] as const;

// Keep known public providers visible here; the suffix check also rejects providers not listed.
export const BLOCKED_PUBLIC_EMAIL_PROVIDERS = [
  "gmail.com",
  "outlook.com",
  "hotmail.com",
  "protonmail.com",
  "proton.me",
  "zohomail.in",
  "yahoo.com",
  "icloud.com",
  "live.com",
  "msn.com",
  "aol.com",
  "mail.com",
  "gmx.com",
] as const;

export const INVALID_EMAIL_MESSAGE = "Enter a valid email address.";
export const INSTITUTIONAL_EMAIL_ERROR_MESSAGE =
  "Please use your college email address (.ac.in or .edu.in).";

const EMAIL_PATTERN =
  /^([A-Z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[A-Z0-9!#$%&'*+/=?^_`{|}~-]+)*)@((?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,63})$/i;

export type InstitutionalEmailValidation =
  | { valid: true; normalizedEmail: string; error: null }
  | { valid: false; normalizedEmail: null; error: string };

export function validateInstitutionalEmail(email: string): InstitutionalEmailValidation {
  // Ignore only surrounding whitespace; internal whitespace and malformed addresses remain invalid.
  const trimmedEmail = email.trim();
  const match = EMAIL_PATTERN.exec(trimmedEmail);
  if (!match || match[1].length > 64 || trimmedEmail.length > 254) {
    return { valid: false, normalizedEmail: null, error: INVALID_EMAIL_MESSAGE };
  }

  const normalizedEmail = trimmedEmail.toLowerCase();
  const domain = match[2].toLowerCase();

  // Check known provider domains explicitly, including any subdomain of a listed provider.
  if (
    BLOCKED_PUBLIC_EMAIL_PROVIDERS.some(
      (provider) => domain === provider || domain.endsWith(`.${provider}`),
    )
  ) {
    return { valid: false, normalizedEmail: null, error: INSTITUTIONAL_EMAIL_ERROR_MESSAGE };
  }

  // Academic suffix matching is intentionally open-ended, not tied to individual colleges.
  const isInstitutional = ALLOWED_INSTITUTIONAL_EMAIL_SUFFIXES.some((suffix) => domain.endsWith(suffix));
  if (!isInstitutional) {
    return { valid: false, normalizedEmail: null, error: INSTITUTIONAL_EMAIL_ERROR_MESSAGE };
  }

  return { valid: true, normalizedEmail, error: null };
}
