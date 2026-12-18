import { getAccessToken, setToken } from "@/lib/auth-store";
import type { components } from "./types.gen";

export type Schemas = components["schemas"];

export type Me = Schemas["UserOut"];
export type AuthConfig = Schemas["AuthConfigOut"];
export type TokenResponse = Schemas["TokenResponse"];
export type Bootstrap = Schemas["BootstrapOut"];
export type MeUpdate = Schemas["MeUpdate"];
export type Hostel = Schemas["HostelOut"];
export type College = Schemas["CollegeOut"];
export type Dish = Schemas["DishOut"];
export type Dislikes = Schemas["DislikesOut"];
export type MenuItem = Schemas["MenuItemOut"];
export type MenuDay = Schemas["MenuDayOut"];
export type MenuWeek = Schemas["MenuWeekOut"];
export type Tonight = Schemas["TonightOut"];
export type Recommendation = Schemas["RecommendationOut"];
export type Trigger = Schemas["TriggerOut"];
export type OrderIntent = Schemas["OrderIntentOut"];
export type Cart = Schemas["CartOut"];
export type Order = Schemas["OrderOut"];
export type FeedbackOut = Schemas["FeedbackOut"];
export type FeedbackResponse = Schemas["FeedbackRequest"]["response"];
export type FeedbackHistoryItem = Schemas["FeedbackHistoryItem"];
export type FeedbackHistoryOut = Schemas["FeedbackHistoryOut"];
export type MessageOut = Schemas["MessageOut"];
export type RepPublishOut = Schemas["RepPublishOut"];
export type SwiggyStart = Schemas["SwiggyStartOut"];
export type Notification = Schemas["NotificationOut"];
export type NotificationsOut = Schemas["NotificationsOut"];
export type RepItem = Schemas["RepItemOut"];
export type RepMenu = Schemas["RepMenuOut"];
export type RepMenuSummary = Schemas["RepMenuSummaryOut"];
export type RepDraftItem = Schemas["RepItemIn"];
export type SwiggyStatus = Schemas["SwiggyStatusOut"];
export type NudgeJob = Schemas["NudgeJobOut"];
export type SeedSummary = Schemas["SeedSummaryOut"];
export type Funnel = Schemas["FunnelOut"];
export type FunnelStage = Schemas["FunnelStage"];
export type JobRun = Schemas["JobRunOut"];
export type McpCall = Schemas["McpCallOut"];

const BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "");

export function apiBaseUrl(): string {
  if (BASE) return BASE;
  if (import.meta.env.DEV) return "http://127.0.0.1:8000";
  return "";
}

export class ApiError extends Error {
  code: string;
  status: number;
  retryable: boolean;

  constructor(code: string, message: string, status: number, retryable = false) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.retryable = retryable;
  }
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error && error.message) {
    if (/failed to fetch|networkerror|load failed/i.test(error.message)) {
      return "Can't reach Mess Mode right now. Check your connection and try again.";
    }
    return error.message;
  }
  return "Something went wrong. Please try again.";
}

type QueryValue = string | number | boolean | null | undefined;

export interface ApiOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  query?: Record<string, QueryValue>;
  signal?: AbortSignal;
  /** Skip the automatic bearer token (used by public auth config calls). */
  anonymous?: boolean;
}

function buildUrl(path: string, query?: Record<string, QueryValue>): string {
  const base = apiBaseUrl();
  const full = path.startsWith("http") ? path : `${base}${path}`;
  const url = new URL(full, typeof window !== "undefined" ? window.location.origin : "http://localhost");
  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value === undefined || value === null || value === "") continue;
      url.searchParams.set(key, String(value));
    }
  }
  return url.toString();
}

export async function api<T>(path: string, options: ApiOptions = {}): Promise<T> {
  const { method = "GET", body, query, signal, anonymous = false } = options;
  const token = anonymous ? null : await getAccessToken();
  const headers: Record<string, string> = { Accept: "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;

  let requestBody: BodyInit | undefined;
  if (body instanceof FormData) {
    requestBody = body;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    requestBody = JSON.stringify(body);
  }

  let response: Response;
  try {
    response = await fetch(buildUrl(path, query), {
      method,
      headers,
      body: requestBody,
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(
      "NETWORK_ERROR",
      "Can't reach Mess Mode right now. Check your connection and try again.",
      0,
      true,
    );
  }

  if (!response.ok) {
    let code = "HTTP_ERROR";
    let message = `Request failed (${response.status})`;
    let retryable = response.status >= 500;
    try {
      const payload = (await response.json()) as { error?: { code?: string; message?: string; retryable?: boolean } };
      if (payload?.error) {
        code = payload.error.code ?? code;
        message = payload.error.message ?? message;
        retryable = payload.error.retryable ?? retryable;
      } else if (payload && Array.isArray((payload as { detail?: unknown }).detail)) {
        code = "VALIDATION_ERROR";
        message = "Check the details and try again.";
      }
    } catch {
      // Non-JSON error body; keep the generic message.
    }
    if (response.status === 401 && token) {
      // Expired or revoked token: drop it so guards send the user back to sign in.
      setToken(null);
    }
    throw new ApiError(code, message, response.status, retryable);
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}
