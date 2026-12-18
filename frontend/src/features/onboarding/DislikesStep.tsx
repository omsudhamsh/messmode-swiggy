import { Check, Plus, Search, Sparkles } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

import { errorMessage } from "@/api/client";
import { useDishes, useDislikes, usePutDislikes, useSession } from "@/api/queries";
import type { Dish } from "@/api/client";
import { ErrorState } from "@/components/feedback/States";
import { Button } from "@/components/ui/Button";
import { Chip } from "@/components/ui/Chip";
import { Input } from "@/components/ui/Input";
import { Skeleton } from "@/components/ui/Skeleton";
import { cn } from "@/lib/cn";
import { pluralize } from "@/lib/format";
import { OnboardingShell } from "./OnboardingShell";

const MIN_DISLIKES = 3;

function categoryOf(dish: Dish): string {
  return dish.category ?? "Everything";
}

export default function DislikesStep() {
  const navigate = useNavigate();
  const session = useSession();
  const dislikes = useDislikes(session.isSuccess);
  const putDislikes = usePutDislikes();

  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [activeCategory, setActiveCategory] = useState<string>("All");
  const [query, setQuery] = useState("");
  const [error, setError] = useState<string | null>(null);

  // Prefill from the user's existing profile when they return to this step.
  useEffect(() => {
    if (dislikes.data && selected.size === 0 && dislikes.data.count > 0) {
      setSelected(new Set(dislikes.data.items.map((dish) => dish.id)));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dislikes.data]);

  const dishes = useDishes(query, session.isSuccess);

  const categories = useMemo(() => {
    const order: string[] = ["All"];
    for (const dish of dishes.data ?? []) {
      const category = categoryOf(dish);
      if (!order.includes(category)) order.push(category);
    }
    return order;
  }, [dishes.data]);

  const visible = useMemo(() => {
    const items = dishes.data ?? [];
    if (activeCategory === "All") return items;
    return items.filter((dish) => categoryOf(dish) === activeCategory);
  }, [dishes.data, activeCategory]);

  const suggestions = useMemo(() => {
    const items = dishes.data ?? [];
    const defaults = items.filter((dish) => dish.is_default_trigger);
    const rest = items.filter((dish) => !dish.is_default_trigger);
    return [...defaults, ...rest].slice(0, 6).filter((dish) => !selected.has(dish.id));
  }, [dishes.data, selected]);

  function toggle(id: string) {
    setError(null);
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  async function save() {
    if (selected.size < MIN_DISLIKES) {
      setError(`Pick at least ${MIN_DISLIKES} dishes you'd rather skip — that's how the dinner match learns.`);
      return;
    }
    setError(null);
    try {
      await putDislikes.mutateAsync([...selected]);
      navigate("/onboarding/budget", { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  const ready = selected.size >= MIN_DISLIKES;

  return (
    <OnboardingShell
      step="dislikes"
      eyebrow="Step 3 of 6 · Your skip list"
      title="Which dishes make you skip dinner?"
      subtitle={`Pick at least ${MIN_DISLIKES}. These never leave your phone — restaurants never see them.`}
    >
      {error ? (
        <p
          role="alert"
          className="mb-4 rounded-control border border-danger/20 bg-danger-soft px-3.5 py-2.5 text-[13px] font-medium text-danger"
        >
          {error}
        </p>
      ) : null}

      <div className="rounded-card border border-gold/45 bg-gold-soft/70 p-3.5">
        <p className="flex items-center gap-1.5 text-[13px] font-semibold text-ink">
          <Sparkles className="size-4 text-gold" aria-hidden="true" />
          Common culprits on our campus
        </p>
        <div className="mt-2.5 flex flex-wrap gap-2">
          {suggestions.length === 0 && dishes.isLoading ? (
            <Skeleton className="h-9 w-40" />
          ) : suggestions.length === 0 ? (
            <p className="text-[12.5px] text-muted">You&apos;ve picked the usual suspects already.</p>
          ) : (
            suggestions.map((dish) => (
              <Chip key={dish.id} onClick={() => toggle(dish.id)} showIcon tone="gold">
                {dish.canonical_name}
              </Chip>
            ))
          )}
        </div>
      </div>

      <div className="sticky top-0 z-10 -mx-1 mt-4 bg-cream/95 px-1 py-2 backdrop-blur">
        <Input
          label="Search dishes"
          placeholder="karela, dal, fried rice…"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          autoComplete="off"
        />
        <div className="no-scrollbar mt-2.5 flex gap-1.5 overflow-x-auto pb-1">
          {categories.map((category) => (
            <button
              key={category}
              type="button"
              aria-pressed={category === activeCategory}
              onClick={() => setActiveCategory(category)}
              className={cn(
                "min-h-9 shrink-0 rounded-full border px-3 text-[12.5px] font-medium transition-colors",
                category === activeCategory
                  ? "border-ink bg-ink text-cream"
                  : "border-line bg-surface text-ink-2 hover:border-ink/25",
              )}
            >
              {category}
            </button>
          ))}
        </div>
      </div>

      {dishes.isLoading || dislikes.isLoading ? (
        <div className="mt-3 flex flex-wrap gap-2" aria-busy="true">
          {Array.from({ length: 10 }, (_, index) => (
            <Skeleton key={index} className="h-11 w-28 rounded-full" />
          ))}
        </div>
      ) : dishes.isError ? (
        <div className="mt-4">
          <ErrorState
            title="Couldn't load the dish list"
            message={errorMessage(dishes.error)}
            onRetry={() => void dishes.refetch()}
          />
        </div>
      ) : visible.length === 0 ? (
        <p className="mt-5 text-center text-sm text-ink-2">
          <Search className="mx-auto mb-2 size-5 text-muted" aria-hidden="true" />
          Nothing matches “{query}”. Try a local name like <em>kakarakaya</em> or <em>pappu</em>.
        </p>
      ) : (
        <div className="mt-2 flex flex-wrap gap-2 pb-2">
          {visible.map((dish) => {
            const active = selected.has(dish.id);
            return (
              <Chip
                key={dish.id}
                active={active}
                showIcon
                onClick={() => toggle(dish.id)}
                tone={dish.is_default_trigger && !active ? "orange" : "default"}
              >
                {dish.canonical_name}
              </Chip>
            );
          })}
        </div>
      )}

      <div className="mt-auto pt-5">
        <div
          className="mb-3 flex items-center justify-between rounded-control border border-line bg-surface px-4 py-3"
          aria-live="polite"
        >
          <span className="text-[13px] text-ink-2">
            {ready
              ? `${pluralize(selected.size, "dish")} on your skip list`
              : `Pick ${MIN_DISLIKES - selected.size} more to continue`}
          </span>
          <span
            className={cn(
              "micro rounded-full px-2 py-1",
              ready ? "bg-forest-soft text-forest" : "bg-ink/[0.06] text-muted",
            )}
            aria-hidden="true"
          >
            {selected.size}/{MIN_DISLIKES}+
          </span>
        </div>
        <Button size="lg" fullWidth loading={putDislikes.isPending} onClick={() => void save()}>
          {ready ? (
            <>
              <Check className="size-4" aria-hidden="true" />
              Save my skip list
            </>
          ) : (
            <>
              <Plus className="size-4" aria-hidden="true" />
              Keep picking
            </>
          )}
        </Button>
      </div>
    </OnboardingShell>
  );
}