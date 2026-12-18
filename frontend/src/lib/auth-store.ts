import { useSyncExternalStore } from "react";

const KEY = "mm_token";
const clerkConfigured = Boolean(import.meta.env.VITE_CLERK_PUBLISHABLE_KEY?.trim());

function readInitial(): string | null {
  if (typeof window === "undefined" || clerkConfigured) return null;
  try {
    return window.localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

let token: string | null = readInitial();
let tokenProvider: (() => Promise<string | null>) | null = null;
let providerSignOut: (() => Promise<void>) | null = null;
const listeners = new Set<() => void>();

function emit() {
  for (const listener of listeners) listener();
}

export function getToken(): string | null {
  return token;
}

export function setToken(next: string | null, persist = true) {
  token = next;
  if (persist) {
    try {
      if (next) window.localStorage.setItem(KEY, next);
      else window.localStorage.removeItem(KEY);
    } catch {
      // Private mode / storage disabled: keep the in-memory token.
    }
  }
  emit();
}

export function setAuthProvider(
  getAccessToken: (() => Promise<string | null>) | null,
  signOut: (() => Promise<void>) | null,
) {
  tokenProvider = getAccessToken;
  providerSignOut = signOut;
  if (getAccessToken && typeof window !== "undefined") {
    try {
      window.localStorage.removeItem(KEY);
    } catch {
      // Private mode / storage disabled: keep the in-memory session only.
    }
  }
}

export async function getAccessToken(): Promise<string | null> {
  if (!tokenProvider) return token;
  const freshToken = await tokenProvider();
  if (freshToken !== token) setToken(freshToken, false);
  return freshToken;
}

export async function signOutProvider(): Promise<void> {
  if (providerSignOut) await providerSignOut();
}

export function subscribeToken(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useToken(): string | null {
  return useSyncExternalStore(subscribeToken, getToken, () => null);
}
