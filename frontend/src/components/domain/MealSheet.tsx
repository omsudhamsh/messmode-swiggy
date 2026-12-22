import { useState } from "react";
import {
  AlertCircle,
  Banknote,
  CheckCircle2,
  Clock3,
  MapPin,
  ShieldCheck,
} from "lucide-react";

import { errorMessage, type Order, type OrderIntent, type Recommendation } from "@/api/client";
import { useConfirmOrder, usePrepareOrder } from "@/api/queries";
import { Button } from "@/components/ui/Button";
import { Sheet } from "@/components/ui/Sheet";
import { inr } from "@/lib/format";
import { etaAnchorHhmm, formatHhmm } from "@/lib/time";

export interface MealSheetProps {
  rec: Recommendation;
  closeAt: string;
  maxPrice: number;
  onClose: () => void;
}

export function MealSheet({ rec, closeAt, maxPrice, onClose }: MealSheetProps) {
  const [intent, setIntent] = useState<OrderIntent | null>(null);
  const [order, setOrder] = useState<Order | null>(null);
  const [error, setError] = useState<string | null>(null);
  const prepare = usePrepareOrder();
  const confirm = useConfirmOrder();
  const cart = intent?.cart;
  const overBudget = Boolean(cart && cart.to_pay > maxPrice);
  const arrives = rec.arrives_by ? formatHhmm(rec.arrives_by) : null;
  const etaAnchor = etaAnchorHhmm(rec.arrives_by, rec.eta_min);

  async function buildCart() {
    setError(null);
    try {
      setIntent(await prepare.mutateAsync(rec.id));
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function placeOrder() {
    if (!intent) return;
    setError(null);
    try {
      setOrder(await confirm.mutateAsync(intent.intent_id));
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  const title = order ? "Order placed" : cart ? "Confirm your cart" : "Your meal pick";
  const subtitle = order
    ? order.provider === "mock"
      ? "Mock checkout recorded. No live restaurant order was sent."
      : "Your order is confirmed."
    : cart
      ? "Review the address, charges and Cash on Delivery total."
      : `${rec.item} · ${rec.restaurant_name}`;

  return (
    <Sheet open onClose={onClose} title={title} subtitle={subtitle}>
      {order ? (
        <div className="space-y-4 py-2">
          <div className="flex items-start gap-3 rounded-card border border-forest/20 bg-forest-soft p-4 text-forest">
            <CheckCircle2 className="mt-0.5 size-5 shrink-0" aria-hidden="true" />
            <div>
            <p className="font-semibold">{order.provider === "mock" ? "Demo order confirmed" : "Order confirmed"}</p>
            <p className="mt-1 text-sm">
              Status: {order.status}. Payment: Cash on Delivery.
              {order.provider === "mock" ? " No live restaurant order was sent." : ""}
            </p>
            </div>
          </div>
          <div className="rounded-control border border-line bg-cream/60 p-4 text-sm">
            <p className="font-semibold text-ink">{order.restaurant_name ?? rec.restaurant_name}</p>
            <p className="mt-1 text-ink-2">{order.item_name ?? rec.item}</p>
            <p className="mt-2 font-semibold text-ink">Total {inr(order.total)}</p>
            {order.provider_order_id ? (
              <p className="mt-1 break-all text-xs text-muted">Order reference: {order.provider_order_id}</p>
            ) : null}
          </div>
          <Button fullWidth onClick={onClose}>Done</Button>
        </div>
      ) : cart ? (
        <div className="space-y-4 py-1">
          <div className="rounded-card border border-line bg-cream/60 p-4">
            <p className="font-semibold text-ink">{cart.restaurant_name}</p>
            <ul className="mt-2 space-y-1.5 text-sm text-ink-2">
              {cart.items.map((item, index) => (
                <li key={`${item.name}-${index}`} className="flex justify-between gap-3">
                  <span>{item.qty} × {item.name}</span>
                  <span className="shrink-0">{inr(item.price * item.qty)}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="flex items-start gap-2 rounded-control border border-line bg-surface px-3.5 py-3 text-sm text-ink-2">
            <MapPin className="mt-0.5 size-4 shrink-0 text-orange-deep" aria-hidden="true" />
            <span>{cart.address_label}</span>
          </div>

          <dl className="space-y-2 rounded-control border border-line bg-surface px-4 py-3 text-sm">
            <div className="flex justify-between gap-3 text-ink-2">
              <dt>Items</dt><dd>{inr(cart.item_total)}</dd>
            </div>
            <div className="flex justify-between gap-3 text-ink-2">
              <dt>Delivery fee</dt><dd>{cart.delivery_fee == null ? "Included in total" : inr(cart.delivery_fee)}</dd>
            </div>
            <div className="flex justify-between gap-3 text-ink-2">
              <dt>Taxes</dt><dd>{cart.taxes == null ? "Included in total" : inr(cart.taxes)}</dd>
            </div>
            <div className="flex justify-between gap-3 border-t border-line pt-2 font-bold text-ink">
              <dt>Total to pay</dt><dd>{inr(cart.to_pay)}</dd>
            </div>
          </dl>

          <div className="flex items-center justify-between gap-3 rounded-control bg-forest-soft px-4 py-3 text-sm text-forest">
            <span className="flex items-center gap-2 font-semibold">
              <Banknote className="size-4" aria-hidden="true" />
              Cash on Delivery
            </span>
            <span>{cart.eta_min} min</span>
          </div>
          <p className="flex items-start gap-2 text-xs leading-relaxed text-muted">
            <ShieldCheck className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            {cart.provider === "swiggy"
              ? "No order has been placed yet. Confirm below to place a Cash on Delivery order in your connected Swiggy account."
              : "No order has been placed yet. Confirm below only if you want to proceed. This demo uses the seeded catalog."}
          </p>
          {overBudget ? (
            <p role="alert" className="flex items-start gap-2 rounded-control bg-danger-soft px-3.5 py-3 text-sm text-danger">
              <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
              This cart totals {inr(cart.to_pay)}, above your {inr(maxPrice)} all-in budget. Choose another option.
            </p>
          ) : null}
          {error ? (
            <p role="alert" className="flex items-start gap-2 rounded-control bg-danger-soft px-3.5 py-3 text-sm text-danger">
              <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
              {error}
            </p>
          ) : null}
          <div className="grid gap-2 sm:grid-cols-2">
            <Button variant="secondary" onClick={() => setIntent(null)} disabled={confirm.isPending}>
              Back to meal
            </Button>
            <Button onClick={() => void placeOrder()} loading={confirm.isPending} disabled={overBudget}>
              Place COD order · {inr(cart.to_pay)}
            </Button>
          </div>
        </div>
      ) : (
        <div className="space-y-4 py-1">
          <div className="rounded-card border border-line bg-cream/60 p-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="font-display text-lg font-bold text-ink">{rec.item}</p>
                <p className="mt-1 text-sm text-ink-2">{rec.restaurant_name}</p>
              </div>
              <p className="shrink-0 font-display text-xl font-extrabold text-ink">{inr(rec.price)}</p>
            </div>
            <p className="mt-3 flex items-center gap-1.5 border-t border-line pt-3 text-xs font-medium text-forest">
              <Clock3 className="size-3.5" aria-hidden="true" />
              {rec.eta_min} min{etaAnchor ? ` from ${formatHhmm(etaAnchor)}` : ""}
              {arrives ? ` · arrives by ${arrives}` : ""} · mess closes at {formatHhmm(closeAt)}
            </p>
          </div>
          <p className="text-xs leading-relaxed text-muted">
            The total includes delivery and taxes. One tap builds a ready cart; the exact cart total
            is checked against your all-in budget before you can place the order.
          </p>
          {error ? (
            <p role="alert" className="flex items-start gap-2 rounded-control bg-danger-soft px-3.5 py-3 text-sm text-danger">
              <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
              {error}
            </p>
          ) : null}
          <div className="grid gap-2 sm:grid-cols-2">
            <Button variant="secondary" onClick={onClose} disabled={prepare.isPending}>Not now</Button>
            <Button onClick={() => void buildCart()} loading={prepare.isPending}>
              Build ready cart
            </Button>
          </div>
        </div>
      )}
    </Sheet>
  );
}
