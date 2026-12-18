import { api } from "@/api/client";

export type PushState = "granted" | "denied" | "unsupported" | "unconfigured" | "error";

export interface PushResult {
  ok: boolean;
  state: PushState;
  message: string;
}

function urlBase64ToUint8Array(base64String: string): Uint8Array<ArrayBuffer> {
  const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
  const raw = window.atob(base64);
  const buffer = new ArrayBuffer(raw.length);
  const output = new Uint8Array(buffer);
  for (let i = 0; i < raw.length; i += 1) output[i] = raw.charCodeAt(i);
  return output;
}

export function pushSupported(): boolean {
  return (
    typeof window !== "undefined" &&
    "serviceWorker" in navigator &&
    "PushManager" in window &&
    "Notification" in window
  );
}

export function notificationPermission(): NotificationPermission | "unsupported" {
  if (!pushSupported()) return "unsupported";
  return Notification.permission;
}

function withTimeout<T>(promise: Promise<T>, ms: number, label: string): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const timer = window.setTimeout(() => reject(new Error(label)), ms);
    promise.then(
      (value) => {
        window.clearTimeout(timer);
        resolve(value);
      },
      (error) => {
        window.clearTimeout(timer);
        reject(error);
      },
    );
  });
}

function vapidKey(): string {
  return (import.meta.env.VITE_VAPID_PUBLIC_KEY ?? "").trim();
}

/**
 * Ask for notification permission and register this device's push subscription.
 * Always degrades gracefully: the in-app inbox works without push.
 */
export async function enablePushNotifications(): Promise<PushResult> {
  if (!pushSupported()) {
    return {
      ok: false,
      state: "unsupported",
      message: "This browser can't do web push — dinner nudges still land in your inbox.",
    };
  }
  if (!vapidKey()) {
    return {
      ok: false,
      state: "unconfigured",
      message: "Push isn't configured on this build — dinner nudges land in your inbox instead.",
    };
  }
  if (Notification.permission === "denied") {
    return {
      ok: false,
      state: "denied",
      message: "Notifications are blocked in your browser settings. Your in-app inbox still works.",
    };
  }
  try {
    const permission =
      Notification.permission === "granted" ? "granted" : await Notification.requestPermission();
    if (permission !== "granted") {
      return {
        ok: false,
        state: "denied",
        message: "No worries — dinner nudges still land in your inbox.",
      };
    }
    const registration = await withTimeout(navigator.serviceWorker.ready, 6000, "service worker not ready");
    let subscription = await registration.pushManager.getSubscription();
    if (!subscription) {
      subscription = await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlBase64ToUint8Array(vapidKey()),
      });
    }
    const json = subscription.toJSON();
    if (!json.endpoint || !json.keys?.p256dh || !json.keys.auth) {
      throw new Error("Push subscription is missing keys.");
    }
    await api("/v1/push/subscribe", {
      method: "POST",
      body: {
        endpoint: json.endpoint,
        keys: { p256dh: json.keys.p256dh, auth: json.keys.auth },
        user_agent: navigator.userAgent.slice(0, 300),
      },
    });
    return { ok: true, state: "granted", message: "Dinner nudges are on for this device." };
  } catch (error) {
    const detail = error instanceof Error ? error.message : "";
    if (detail === "service worker not ready") {
      return {
        ok: false,
        state: "error",
        message: "Push isn't active in dev mode — dinner nudges land in your inbox instead.",
      };
    }
    return {
      ok: false,
      state: "error",
      message: "Couldn't turn on push right now. Dinner nudges still land in your inbox.",
    };
  }
}

/** Remove this device's push subscription (best effort). */
export async function disablePushNotifications(): Promise<void> {
  if (!pushSupported()) return;
  try {
    const registration = await withTimeout(navigator.serviceWorker.ready, 3000, "service worker not ready");
    const subscription = await registration.pushManager.getSubscription();
    if (!subscription) return;
    const endpoint = subscription.endpoint;
    await subscription.unsubscribe();
    await api("/v1/push/subscribe", { method: "DELETE", body: { endpoint } });
  } catch {
    // Nothing to clean up on this device.
  }
}
