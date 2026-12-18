import { useSyncExternalStore } from "react";

import { defaultDemoAt } from "./time";

const KEY = "mm_demo_at";
const LIVE = "live";

const listeners = new Set<() => void>();

export function isDemoBuild(): boolean {
  return import.meta.env.VITE_DEMO_MODE === "1";
}

function readStored(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

let cachedRaw: string | null | undefined;
let cachedValue: string | null = null;

/**
 * The demo clock for /v1/tonight?at=.
 * - In demo builds, a fresh session starts at today 6:05 PM IST so the seeded
 *   trigger night always renders its full verdict + three picks.
 * - "live" switches back to the real clock; null disables the override.
 */
export function getDemoAt(): string | null {
  const raw = readStored();
  if (raw === cachedRaw && cachedRaw !== undefined) return cachedValue;
  cachedRaw = raw;
  if (!isDemoBuild()) {
    cachedValue = null;
  } else if (raw === LIVE) {
    cachedValue = null;
  } else if (raw) {
    cachedValue = raw;
  } else {
    cachedValue = defaultDemoAt();
  }
  return cachedValue;
}

export function getDemoAtRaw(): string | null {
  return readStored();
}

export function setDemoAt(at: string | null) {
  try {
    if (at === null) window.localStorage.setItem(KEY, LIVE);
    else window.localStorage.setItem(KEY, at);
  } catch {
    // ignore storage failures
  }
  cachedRaw = undefined;
  for (const listener of listeners) listener();
}

export function resetDemoClockPreference() {
  try {
    window.localStorage.removeItem(KEY);
  } catch {
    // ignore
  }
  cachedRaw = undefined;
  for (const listener of listeners) listener();
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useDemoAt(): string | null {
  return useSyncExternalStore(subscribe, getDemoAt, () => null);
}

/** istDate part (YYYY-MM-DD) of an ISO timestamp with offset, or today's demo date. */
export function demoDateOf(at: string | null): string {
  if (at && at.length >= 10) return at.slice(0, 10);
  return defaultDemoAt().slice(0, 10);
}
