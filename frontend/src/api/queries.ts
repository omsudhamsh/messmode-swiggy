import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, isApiError } from "./client";
import type {
  AuthConfig,
  Bootstrap,
  College,
  Dislikes,
  Dish,
  FeedbackHistoryOut,
  FeedbackOut,
  FeedbackResponse,
  Funnel,
  Hostel,
  JobRun,
  McpCall,
  Me,
  MeUpdate,
  MenuWeek,
  MessageOut,
  NudgeJob,
  Order,
  OrderIntent,
  RepDraftItem,
  RepMenu,
  RepMenuSummary,
  RepPublishOut,
  SeedSummary,
  SwiggyStart,
  SwiggyStatus,
  Tonight,
  TokenResponse,
  NotificationsOut,
} from "./client";
import { setToken, signOutProvider, useToken } from "@/lib/auth-store";

const SESSION_KEY = ["session"] as const;

export const qk = {
  authConfig: ["auth-config"] as const,
  session: SESSION_KEY,
  hostels: ["hostels"] as const,
  colleges: (q: string) => ["colleges", q] as const,
  dishes: (q: string) => ["dishes", q] as const,
  dislikes: ["dislikes"] as const,
  menu: (weekStart?: string) => ["menu", weekStart ?? "current"] as const,
  tonight: (at: string | null) => ["tonight", at ?? "live"] as const,
  tonightAll: ["tonight"] as const,
  orders: ["orders"] as const,
  order: (id: string) => ["order", id] as const,
  notifications: ["notifications"] as const,
  feedbackHistory: ["feedback-history"] as const,
  swiggy: ["swiggy-status"] as const,
  repMenus: ["rep-menus"] as const,
  repMenu: (id: string) => ["rep-menu", id] as const,
  funnel: (days: number) => ["admin-funnel", days] as const,
  jobRuns: ["admin-job-runs"] as const,
  mcpCalls: ["admin-mcp-calls"] as const,
};

const noRetryOnAuth = (count: number, error: unknown) => {
  if (isApiError(error) && (error.status === 401 || error.status === 403 || error.status === 404)) return false;
  return count < 1;
};

// ---------------------------------------------------------------------------
// Queries
// ---------------------------------------------------------------------------

export function useAuthConfig() {
  return useQuery({
    queryKey: qk.authConfig,
    queryFn: () => api<AuthConfig>("/v1/auth/config", { anonymous: true }),
    staleTime: 5 * 60_000,
    retry: 1,
  });
}

/** Upsert + load the signed-in user; also reports the onboarding step to resume at. */
export function useSession() {
  const token = useToken();
  return useQuery({
    queryKey: qk.session,
    queryFn: () => api<Bootstrap>("/v1/auth/bootstrap", { method: "POST" }),
    enabled: Boolean(token),
    staleTime: 30_000,
    retry: (count, error) => {
      if (isApiError(error) && error.status === 401) return false;
      return count < 1;
    },
  });
}

export function useHostels(enabled = true) {
  return useQuery({
    queryKey: qk.hostels,
    queryFn: () => api<{ items: Hostel[] }>("/v1/hostels").then((r) => r.items),
    enabled,
    staleTime: 5 * 60_000,
  });
}

export function useColleges(q: string, enabled = true) {
  const query = q.trim();
  return useQuery({
    queryKey: qk.colleges(query),
    queryFn: () => api<{ items: College[] }>("/v1/colleges", { query: { q: query } }).then((r) => r.items),
    enabled: enabled && query.length >= 1,
    staleTime: 5 * 60_000,
  });
}

export function useDishes(q: string, enabled = true) {
  return useQuery({
    queryKey: qk.dishes(q),
    queryFn: () => api<{ items: Dish[] }>("/v1/dishes", { query: { q } }).then((r) => r.items),
    enabled,
    staleTime: 5 * 60_000,
    placeholderData: (previous) => previous,
  });
}

export function useDislikes(enabled = true) {
  return useQuery({
    queryKey: qk.dislikes,
    queryFn: () => api<Dislikes>("/v1/me/dislikes"),
    enabled,
    staleTime: 30_000,
  });
}

export function useMenu(weekStart?: string, enabled = true) {
  return useQuery({
    queryKey: qk.menu(weekStart),
    queryFn: () => api<MenuWeek>("/v1/menus/current", { query: { week_start: weekStart } }),
    enabled,
    retry: (count, error) => (isApiError(error) && error.status === 404 ? false : count < 1),
  });
}

export function useTonight(at: string | null, enabled = true) {
  return useQuery({
    queryKey: qk.tonight(at),
    queryFn: () => api<Tonight>("/v1/tonight", { query: { at: at ?? undefined } }),
    enabled,
    staleTime: 15_000,
    retry: 1,
  });
}

export function useOrders(enabled = true) {
  return useQuery({
    queryKey: qk.orders,
    queryFn: () => api<{ items: Order[] }>("/v1/orders").then((r) => r.items),
    enabled,
    staleTime: 15_000,
  });
}

export function useOrder(id: string | undefined) {
  return useQuery({
    queryKey: qk.order(id ?? ""),
    queryFn: () => api<Order>(`/v1/orders/${id}`),
    enabled: Boolean(id),
    retry: noRetryOnAuth,
  });
}

export function useNotifications(enabled = true) {
  const token = useToken();
  return useQuery({
    queryKey: qk.notifications,
    queryFn: () => api<NotificationsOut>("/v1/notifications"),
    enabled: enabled && Boolean(token),
    staleTime: 15_000,
  });
}

export function useFeedbackHistory(enabled = true) {
  return useQuery({
    queryKey: qk.feedbackHistory,
    queryFn: () => api<FeedbackHistoryOut>("/v1/feedback"),
    enabled,
    staleTime: 15_000,
  });
}

export function useSwiggyStatus(enabled = true) {
  const token = useToken();
  return useQuery({
    queryKey: qk.swiggy,
    queryFn: () => api<SwiggyStatus>("/v1/integrations/swiggy/status"),
    enabled: enabled && Boolean(token),
    staleTime: 30_000,
    retry: 1,
  });
}

export function useRepMenus(enabled = true) {
  return useQuery({
    queryKey: qk.repMenus,
    queryFn: () => api<{ items: RepMenuSummary[] }>("/v1/rep/menus").then((r) => r.items),
    enabled,
    staleTime: 15_000,
  });
}

export function useRepMenu(id: string | undefined) {
  return useQuery({
    queryKey: qk.repMenu(id ?? ""),
    queryFn: () => api<RepMenu>(`/v1/rep/menus/${id}`),
    enabled: Boolean(id),
    retry: noRetryOnAuth,
  });
}

export function useFunnel(days: number, enabled = true) {
  return useQuery({
    queryKey: qk.funnel(days),
    queryFn: () => api<Funnel>("/v1/admin/funnel", { query: { days } }),
    enabled,
    staleTime: 15_000,
  });
}

export function useJobRuns(enabled = true) {
  return useQuery({
    queryKey: qk.jobRuns,
    queryFn: () => api<{ items: JobRun[] }>("/v1/admin/job-runs").then((r) => r.items),
    enabled,
    staleTime: 15_000,
  });
}

export function useMcpCalls(enabled = true) {
  return useQuery({
    queryKey: qk.mcpCalls,
    queryFn: () => api<{ items: McpCall[] }>("/v1/admin/mcp-calls").then((r) => r.items),
    enabled,
    staleTime: 15_000,
  });
}

// ---------------------------------------------------------------------------
// Session mutations
// ---------------------------------------------------------------------------

function rememberSession(qc: ReturnType<typeof useQueryClient>, boot: Bootstrap) {
  qc.setQueryData<Bootstrap>(qk.session, boot);
}

/** Dev mode: exchange an email for a local HS256 token, then bootstrap the profile. */
export function useDevSignIn() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (vars: { email: string; displayName?: string }): Promise<Bootstrap> => {
      const result = await api<TokenResponse>("/v1/auth/dev-login", {
        method: "POST",
        anonymous: true,
        body: { email: vars.email, display_name: vars.displayName ?? null },
      });
      setToken(result.access_token);
      try {
        return await api<Bootstrap>("/v1/auth/bootstrap", { method: "POST" });
      } catch (error) {
        setToken(null);
        throw error;
      }
    },
    onSuccess: (boot) => rememberSession(qc, boot),
  });
}

/** Supabase mode: trade a Supabase access token for a Mess Mode session. */
export function useTokenSignIn() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (accessToken: string): Promise<Bootstrap> => {
      setToken(accessToken);
      try {
        return await api<Bootstrap>("/v1/auth/bootstrap", { method: "POST" });
      } catch (error) {
        setToken(null);
        throw error;
      }
    },
    onSuccess: (boot) => rememberSession(qc, boot),
  });
}

/** Clear credentials + every cached profile/menu for this device. */
export function useSignOut() {
  const qc = useQueryClient();
  return async () => {
    await signOutProvider();
    setToken(null);
    qc.clear();
    try {
      window.localStorage.removeItem("mm-query-cache");
    } catch {
      // storage disabled — nothing persisted to clear
    }
  };
}

export function useUpdateMe() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: MeUpdate) => api<Me>("/v1/me", { method: "PATCH", body: payload }),
    onSuccess: (me) => {
      const previousCollegeId = qc.getQueryData<Bootstrap>(qk.session)?.user.college_id;
      qc.setQueryData<Bootstrap>(qk.session, (old) => {
        if (!old) return old;
        return {
          ...old,
          user: me,
          onboarded: me.onboarded,
          next_step: !me.college_id
            ? "college"
            : !me.hostel_id
              ? "hostel"
              : me.onboarded
                ? "home"
                : old.next_step,
        };
      });
      if (previousCollegeId !== me.college_id) qc.setQueryData<Hostel[]>(qk.hostels, []);
      void qc.invalidateQueries({ queryKey: qk.session });
      void qc.invalidateQueries({ queryKey: qk.hostels });
      void qc.invalidateQueries({ queryKey: qk.tonightAll });
    },
  });
}

export function useCreateHostel() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (name: string) =>
      api<Hostel>("/v1/hostels", { method: "POST", body: { name } }),
    onSuccess: (hostel) => {
      qc.setQueryData<Hostel[]>(qk.hostels, (current) => {
        const hostels = current ?? [];
        return hostels.some((item) => item.id === hostel.id) ? hostels : [...hostels, hostel];
      });
      void qc.invalidateQueries({ queryKey: qk.session });
      void qc.invalidateQueries({ queryKey: qk.tonightAll });
    },
  });
}

export function useDeleteMe() {
  const qc = useQueryClient();
  const signOut = useSignOut();
  return useMutation({
    mutationFn: () => api<MessageOut>("/v1/me", { method: "DELETE" }),
    onSuccess: async () => {
      await signOut();
      qc.clear();
    },
  });
}

// ---------------------------------------------------------------------------
// Feature mutations
// ---------------------------------------------------------------------------

export function usePutDislikes() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (dishIds: string[]) =>
      api<Dislikes>("/v1/me/dislikes", { method: "PUT", body: { dish_ids: dishIds } }),
    onSuccess: (data) => {
      qc.setQueryData(qk.dislikes, data);
      void qc.invalidateQueries({ queryKey: qk.session });
      void qc.invalidateQueries({ queryKey: qk.tonightAll });
      void qc.invalidateQueries({ queryKey: ["menu"] });
    },
  });
}

export function usePrepareOrder() {
  return useMutation({
    mutationFn: (recommendationId: string) =>
      api<OrderIntent>("/v1/orders/prepare", {
        method: "POST",
        body: { recommendation_id: recommendationId },
      }),
  });
}

export function useConfirmOrder() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (intentId: string) =>
      api<Order>("/v1/orders/confirm", {
        method: "POST",
        body: { intent_id: intentId, payment_method: "cash" },
      }),
    onSuccess: (order) => {
      qc.setQueryData(qk.order(order.id), order);
      void qc.invalidateQueries({ queryKey: qk.orders });
      void qc.invalidateQueries({ queryKey: qk.tonightAll });
    },
  });
}

export function useSendFeedback() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (vars: { nudgeId: string; response: FeedbackResponse; reason?: string }) =>
      api<FeedbackOut>("/v1/feedback", {
        method: "POST",
        body: { nudge_id: vars.nudgeId, response: vars.response, reason: vars.reason ?? null },
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: qk.tonightAll });
      void qc.invalidateQueries({ queryKey: qk.notifications });
      void qc.invalidateQueries({ queryKey: qk.dislikes });
      void qc.invalidateQueries({ queryKey: qk.feedbackHistory });
    },
  });
}

export function useMarkNotificationRead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (nudgeId: string) => api(`/v1/notifications/${nudgeId}/read`, { method: "POST" }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: qk.notifications });
      void qc.invalidateQueries({ queryKey: qk.tonightAll });
    },
  });
}

export function useSwiggyStart() {
  return useMutation({
    mutationFn: (returnTo: string) =>
      api<SwiggyStart>("/v1/integrations/swiggy/start", { query: { return_to: returnTo } }),
  });
}

export function useUnlinkSwiggy() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api<MessageOut>("/v1/integrations/swiggy", { method: "DELETE" }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: qk.swiggy });
      void qc.invalidateQueries({ queryKey: qk.tonightAll });
    },
  });
}

export function useUploadRepMenu() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ form }: { form: FormData }) =>
      api<RepMenu>("/v1/rep/menus", { method: "POST", body: form }),
    onSuccess: (menu) => {
      qc.setQueryData(qk.repMenu(menu.id), menu);
      void qc.invalidateQueries({ queryKey: qk.repMenus });
    },
  });
}

export function useSaveRepDraft(menuId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (items: RepDraftItem[]) =>
      api<RepMenu>(`/v1/rep/menus/${menuId}`, { method: "PUT", body: { items } }),
    onSuccess: (menu) => {
      qc.setQueryData(qk.repMenu(menuId), menu);
      void qc.invalidateQueries({ queryKey: qk.repMenus });
    },
  });
}

export function usePublishRepMenu(menuId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api<RepPublishOut>(`/v1/rep/menus/${menuId}/publish`, { method: "POST" }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: qk.repMenu(menuId) });
      void qc.invalidateQueries({ queryKey: qk.repMenus });
      void qc.invalidateQueries({ queryKey: qk.tonightAll });
      void qc.invalidateQueries({ queryKey: ["menu"] });
    },
  });
}

export function useDevRunNudge() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (date: string) =>
      api<NudgeJob>("/v1/dev/run-nudge", { method: "POST", query: { date } }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: qk.tonightAll });
      void qc.invalidateQueries({ queryKey: qk.notifications });
      void qc.invalidateQueries({ queryKey: qk.jobRuns });
      void qc.invalidateQueries({ queryKey: ["admin-funnel"] });
    },
  });
}

export function useDevReset() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api<SeedSummary>("/v1/dev/reset", { method: "POST" }),
    onSuccess: async () => {
      // Deterministic IDs keep the current dev token valid; drop every cached view.
      await qc.resetQueries();
    },
  });
}
