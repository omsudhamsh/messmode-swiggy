import { MessageSquareText, ReceiptText } from "lucide-react";

import { errorMessage, type FeedbackHistoryItem, type Order } from "@/api/client";
import { useFeedbackHistory, useOrders, useSession } from "@/api/queries";
import { ErrorState } from "@/components/feedback/States";
import { AppShell } from "@/components/layout/AppShell";
import { PageHeader } from "@/components/layout/Screen";
import { Skeleton } from "@/components/ui/Skeleton";
import { inr } from "@/lib/format";

function dateLabel(value: string | null | undefined): string {
  if (!value) return "Date not available";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Date not available"
    : date.toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}

function OrderRow({ order }: { order: Order }) {
  return (
    <li className="flex items-start gap-3 border-b border-line py-3 last:border-0 last:pb-0">
      <span className="flex size-10 shrink-0 items-center justify-center rounded-2xl bg-orange-soft text-orange-deep">
        <ReceiptText className="size-[18px]" aria-hidden="true" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-semibold text-ink">{order.item_name ?? "Meal order"}</span>
        <span className="mt-0.5 block text-xs text-muted">
          {order.restaurant_name ?? order.provider} · {dateLabel(order.placed_at)}
        </span>
        <span className="mt-1 inline-block rounded-full bg-ink/[0.06] px-2 py-0.5 text-[10px] font-semibold capitalize text-ink-2">
          {order.status.replace(/_/g, " ")}
        </span>
      </span>
      <span className="shrink-0 text-sm font-bold tabular text-ink">{inr(order.total)}</span>
    </li>
  );
}

function FeedbackRow({ item }: { item: FeedbackHistoryItem }) {
  const label = {
    ate_mess: "Ate at the mess",
    skipped: "Skipped the mess",
    ordered: "Ordered a meal",
    other: "Other",
  }[item.response] ?? item.response;

  return (
    <li className="flex items-start gap-3 border-b border-line py-3 last:border-0 last:pb-0">
      <span className="flex size-10 shrink-0 items-center justify-center rounded-2xl bg-forest-soft text-forest">
        <MessageSquareText className="size-[18px]" aria-hidden="true" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-semibold text-ink">{label}</span>
        <span className="mt-0.5 block text-xs text-muted">
          {item.service_date ?? dateLabel(item.created_at)}
          {item.meal_slot ? ` · ${item.meal_slot}` : ""}
        </span>
        {item.reason ? <span className="mt-1 block text-xs text-ink-2">{item.reason}</span> : null}
      </span>
    </li>
  );
}

export default function ActivityPage() {
  const session = useSession();
  const enabled = session.isSuccess;
  const orders = useOrders(enabled);
  const feedback = useFeedbackHistory(enabled);

  return (
    <AppShell>
      <div className="px-5 pt-5 pb-6">
        <PageHeader
          eyebrow={session.data?.user.college_name ?? "Your account"}
          title="Activity"
          subtitle="Orders and dinner decisions saved to your Mess Mode account."
        />

        {session.isPending ? (
          <div className="space-y-3" aria-busy="true">
            <Skeleton className="h-28 w-full" />
            <Skeleton className="h-28 w-full" />
          </div>
        ) : session.isError ? (
          <ErrorState title="Couldn't load your account" message={errorMessage(session.error)} />
        ) : (
          <div className="space-y-4">
            {orders.isError ? (
              <ErrorState
                title="Couldn't load orders"
                message={errorMessage(orders.error)}
                onRetry={() => void orders.refetch()}
              />
            ) : orders.isPending ? (
              <Skeleton className="h-32 w-full" />
            ) : (
              <section className="rounded-card border border-line bg-surface p-4" aria-labelledby="orders-heading">
                <h2 id="orders-heading" className="font-display text-lg font-bold text-ink">Order history</h2>
                {orders.data?.length ? (
                  <ul className="mt-1 divide-y divide-line">
                    {orders.data.map((order) => <OrderRow key={order.id} order={order} />)}
                  </ul>
                ) : (
                  <p className="mt-2 text-sm text-muted">Your confirmed orders will appear here.</p>
                )}
              </section>
            )}

            {feedback.isError ? (
              <ErrorState
                title="Couldn't load dinner decisions"
                message={errorMessage(feedback.error)}
                onRetry={() => void feedback.refetch()}
              />
            ) : feedback.isPending ? (
              <Skeleton className="h-32 w-full" />
            ) : (
              <section className="rounded-card border border-line bg-surface p-4" aria-labelledby="feedback-heading">
                <h2 id="feedback-heading" className="font-display text-lg font-bold text-ink">Dinner decisions</h2>
                {feedback.data?.items.length ? (
                  <ul className="mt-1 divide-y divide-line">
                    {feedback.data.items.map((item) => <FeedbackRow key={item.id} item={item} />)}
                  </ul>
                ) : (
                  <p className="mt-2 text-sm text-muted">Your feedback on mess nights will appear here.</p>
                )}
              </section>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
}
