const IST = "Asia/Kolkata";

export function pad2(value: number): string {
  return String(value).padStart(2, "0");
}

/** YYYY-MM-DD for the given instant in IST. */
export function istDateStr(date: Date = new Date()): string {
  // en-CA formats as YYYY-MM-DD.
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: IST,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(date);
}

export function todayIst(): string {
  return istDateStr(new Date());
}

/** ISO timestamp with the +05:30 offset for a date string like 2026-12-17. */
export function atIst(dateStr: string, hour = 18, minute = 5): string {
  return `${dateStr}T${pad2(hour)}:${pad2(minute)}:00+05:30`;
}

/**
 * This week's seeded trigger night (Thursday) at 6:05 PM IST — the default demo clock.
 * Seed menus are always anchored to the current IST week, so the demo renders the same
 * verdict + three picks no matter which day the app is opened.
 */
export function defaultDemoAt(): string {
  return atIst(addDays(mondayOf(todayIst()), 3), 18, 5);
}

function dateAtNoonIst(dateStr: string): Date {
  return new Date(`${dateStr}T12:00:00+05:30`);
}

export function addDays(dateStr: string, days: number): string {
  const d = dateAtNoonIst(dateStr);
  d.setUTCDate(d.getUTCDate() + days);
  return istDateStr(d);
}

/** Monday of the week containing dateStr (YYYY-MM-DD). */
export function mondayOf(dateStr: string): string {
  const d = dateAtNoonIst(dateStr);
  const weekday = new Intl.DateTimeFormat("en-US", { timeZone: IST, weekday: "short" }).format(d);
  const index = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].indexOf(weekday);
  const offset = index === 0 ? -6 : 1 - index;
  return addDays(dateStr, offset);
}

/** "19:30" -> "7:30 PM" */
export function formatHhmm(hhmm: string): string {
  const [h, m] = hhmm.split(":").map((part) => Number.parseInt(part, 10));
  if (Number.isNaN(h) || Number.isNaN(m)) return hhmm;
  const suffix = h >= 12 ? "PM" : "AM";
  const hour12 = h % 12 === 0 ? 12 : h % 12;
  return `${hour12}:${pad2(m)} ${suffix}`;
}

/** Recover the recommendation's ETA starting time from its arrival clock and duration. */
export function etaAnchorHhmm(arrivesBy: string | null | undefined, etaMin: number): string | null {
  const match = /^(\d{1,2}):(\d{2})$/.exec(arrivesBy ?? "");
  if (!match || etaMin < 0) return null;
  const hour = Number(match[1]);
  const minute = Number(match[2]);
  if (hour > 23 || minute > 59) return null;
  const totalMinutes = (hour * 60 + minute - etaMin + 1440) % 1440;
  return `${pad2(Math.floor(totalMinutes / 60))}:${pad2(totalMinutes % 60)}`;
}

export function formatClock(date: Date): string {
  return new Intl.DateTimeFormat("en-US", {
    timeZone: IST,
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  }).format(date);
}

export function formatIstTime(iso: string | Date): string {
  const date = typeof iso === "string" ? new Date(iso) : iso;
  if (Number.isNaN(date.getTime())) return "";
  return formatClock(date);
}

export function formatTimeRange(iso: string | Date): string {
  const date = typeof iso === "string" ? new Date(iso) : iso;
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat("en-US", {
    timeZone: IST,
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  })
    .format(date)
    .replace(" AM", " am")
    .replace(" PM", " pm");
}

/** Date-only label: "Thu, 17 Dec" or "Thursday, 17 December". */
export function formatDateLabel(
  dateStr: string,
  opts: { weekday?: "short" | "long" | false; year?: boolean; month?: "short" | "long" } = {},
): string {
  const { weekday = "short", year = false, month = "short" } = opts;
  const date = dateAtNoonIst(dateStr);
  const fmt = new Intl.DateTimeFormat("en-GB", {
    timeZone: IST,
    ...(weekday ? { weekday } : {}),
    day: "numeric",
    month,
    ...(year ? { year: "numeric" } : {}),
  });
  // Intl output is "Thu, 17 Dec" / "Thursday, 17 December" already with en-GB.
  return fmt.format(date).replace(/,/g, ",");
}

export function weekdayShort(dateStr: string): string {
  return new Intl.DateTimeFormat("en-US", { timeZone: IST, weekday: "short" }).format(dateAtNoonIst(dateStr));
}

export function weekdayLong(dateStr: string): string {
  return new Intl.DateTimeFormat("en-US", { timeZone: IST, weekday: "long" }).format(dateAtNoonIst(dateStr));
}

export function dayOfMonth(dateStr: string): string {
  return new Intl.DateTimeFormat("en-GB", { timeZone: IST, day: "numeric" }).format(dateAtNoonIst(dateStr));
}

/** "14–20 Dec" (or with months when the week straddles a month boundary). */
export function formatWeekRange(weekStart: string): string {
  const start = dateAtNoonIst(weekStart);
  const end = dateAtNoonIst(addDays(weekStart, 6));
  const startMonth = new Intl.DateTimeFormat("en-GB", { timeZone: IST, month: "short" }).format(start);
  const endMonth = new Intl.DateTimeFormat("en-GB", { timeZone: IST, month: "short" }).format(end);
  const startDay = new Intl.DateTimeFormat("en-GB", { timeZone: IST, day: "numeric" }).format(start);
  const endDay = new Intl.DateTimeFormat("en-GB", { timeZone: IST, day: "numeric" }).format(end);
  if (startMonth === endMonth) return `${startDay}–${endDay} ${endMonth}`;
  return `${startDay} ${startMonth} – ${endDay} ${endMonth}`;
}

/** "17 Dec, 6:05 pm" in IST from an ISO timestamp. */
export function formatDateTimeShort(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  const day = new Intl.DateTimeFormat("en-GB", { timeZone: IST, day: "numeric", month: "short" }).format(date);
  return `${day}, ${formatTimeRange(date)}`;
}

export function relativeTime(iso: string, now: Date = new Date()): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  const diffSec = Math.round((now.getTime() - date.getTime()) / 1000);
  if (diffSec < 45) return "just now";
  if (diffSec < 3600) return `${Math.max(1, Math.round(diffSec / 60))} min ago`;
  if (diffSec < 86400) return `${Math.round(diffSec / 3600)} hr ago`;
  const days = Math.round(diffSec / 86400);
  if (days === 1) return "yesterday";
  if (days < 7) return `${days} days ago`;
  return formatDateTimeShort(iso);
}

/** Parse a +05:30 / ISO timestamp into its IST date string. */
export function istDateOf(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return todayIst();
  return istDateStr(date);
}
