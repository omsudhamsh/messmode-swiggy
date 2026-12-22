import { BadgeCheck, Clock3, IndianRupee, Star, UtensilsCrossed } from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import type { Recommendation } from "@/api/client";
import { cn } from "@/lib/cn";
import { inr, rankHint, rankLabel } from "@/lib/format";
import { etaAnchorHhmm, formatHhmm } from "@/lib/time";

const rankTone = {
  cheapest: "forest",
  fastest: "orange",
  best_value: "gold",
} as const;

function rankIcon(rank: string) {
  if (rank === "fastest") return <Clock3 className="size-3" aria-hidden="true" />;
  if (rank === "best_value") return <BadgeCheck className="size-3" aria-hidden="true" />;
  return <IndianRupee className="size-3" aria-hidden="true" />;
}

export function RankBadge({ rank }: { rank: string }) {
  const tone = rankTone[rank as keyof typeof rankTone] ?? "neutral";
  return (
    <Badge tone={tone}>
      {rankIcon(rank)}
      {rankLabel(rank)}
    </Badge>
  );
}

export function MealCard({
  rec,
  index,
  onSelect,
}: {
  rec: Recommendation;
  index: number;
  onSelect?: () => void;
}) {
  const arrives = rec.arrives_by ? formatHhmm(rec.arrives_by) : null;
  const etaAnchor = etaAnchorHhmm(rec.arrives_by, rec.eta_min);
  return (
    <button
      type="button"
      onClick={onSelect}
      aria-label={`${rankLabel(rec.rank)} pick: ${rec.item} from ${rec.restaurant_name}, meal price ${inr(rec.price)}${
        rec.estimated_total != null ? `, total ${inr(rec.estimated_total)}` : ""
      }${
        arrives ? `, arrives by ${arrives}` : ""
      }. Review order.`}
      className={cn(
        "group relative w-full overflow-hidden rounded-card border border-line bg-surface p-4 text-left shadow-soft",
        "transition-[transform,border-color,box-shadow] duration-200 hover:-translate-y-0.5 hover:border-orange/40 hover:shadow-lift active:translate-y-0 active:scale-[0.995]",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange focus-visible:ring-offset-2 focus-visible:ring-offset-cream",
        "animate-fade-up",
      )}
      style={{ animationDelay: `${index * 50}ms` }}
    >
      <span className="flex items-start justify-between gap-3">
        <RankBadge rank={rec.rank} />
        {rec.rating != null ? (
          <span className="flex items-center gap-1 text-xs font-semibold text-ink-2">
            <Star className="size-3.5 fill-gold text-gold" aria-hidden="true" />
            <span className="tabular">{rec.rating.toFixed(1)}</span>
          </span>
        ) : null}
      </span>

      <span className="mt-2.5 block font-display text-[17px] font-bold leading-tight tracking-[-0.02em] text-ink">
        {rec.item}
      </span>
      <span className="mt-1 flex items-center gap-1.5 text-[13px] text-muted">
        <UtensilsCrossed className="size-3.5 shrink-0" aria-hidden="true" />
        <span className="truncate">{rec.restaurant_name}</span>
      </span>

      <span className="mt-3 flex items-end justify-between gap-3 border-t border-line/80 pt-3">
        <span className="flex items-baseline gap-2">
          <span className="flex flex-col">
            <span className="font-display text-[22px] font-extrabold tracking-[-0.03em] text-ink tabular">
              {inr(rec.price)}
            </span>
            <span className="text-[11px] text-muted">meal price</span>
          </span>
          <span className="flex flex-col border-l border-line pl-2 text-[11px] text-forest">
            <span>{rankHint(rec.rank)}</span>
            {rec.estimated_total != null ? (
              <span className="font-semibold tabular">
                {rec.provider === "swiggy" ? "" : "≈ "}
                {inr(rec.estimated_total)} total
              </span>
            ) : (
              <span>total verified in cart</span>
            )}
          </span>
        </span>
        <span className="flex shrink-0 flex-col items-end gap-0.5">
          <span className="text-xs font-semibold text-forest tabular">
            {rec.eta_min} min{etaAnchor ? ` from ${formatHhmm(etaAnchor)}` : ""}
          </span>
          {arrives ? (
            <span className="text-[11px] text-muted tabular">by {arrives}</span>
          ) : null}
        </span>
      </span>
    </button>
  );
}
