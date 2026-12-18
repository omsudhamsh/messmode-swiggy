import { useNavigate } from "react-router-dom";

import { useSession, useUpdateMe } from "@/api/queries";
import { OnboardingShell } from "./OnboardingShell";
import { Segmented } from "@/components/ui/Segmented";
import { Slider } from "@/components/ui/Slider";
import { Switch } from "@/components/ui/Switch";
import { Button } from "@/components/ui/Button";
import { inr } from "@/lib/format";
import { useState } from "react";

const PRICE_MIN = 80;
const PRICE_MAX = 200;
const PRICE_STEP = 5;

const DIET_OPTIONS = [
  { value: "any", label: "Any", hint: "No filter" },
  { value: "veg", label: "Veg", hint: "Only veg meals" },
  { value: "nonveg", label: "Non-veg", hint: "Meat ok" },
] as const;

export default function BudgetStep() {
  const navigate = useNavigate();
  const session = useSession();
  const updateMe = useUpdateMe();

  const user = session.data?.user;
  const [maxPrice, setMaxPrice] = useState<number | null>(null);
  const [diet, setDiet] = useState<"any" | "veg" | "nonveg" | null>(null);
  const [avoidRepeats, setAvoidRepeats] = useState<boolean | null>(null);
  const [saving, setSaving] = useState(false);

  const price = maxPrice ?? user?.max_price ?? 120;
  const chosenDiet = diet ?? (user?.diet as "any" | "veg" | "nonveg") ?? "any";
  const repeats = avoidRepeats ?? user?.avoid_repeats ?? true;

  async function save() {
    setSaving(true);
    try {
      await updateMe.mutateAsync({
        max_price: price,
        diet: chosenDiet,
        avoid_repeats: repeats,
        complete_onboarding: true,
      });
      navigate("/onboarding/notifications", { replace: true });
    } finally {
      setSaving(false);
    }
  }

  return (
    <OnboardingShell
      step="budget"
      eyebrow="Step 4 of 6 · Guardrails"
      title="What's a fair price for skipping?"
      subtitle="We only show options whose estimated cart total fits your ceiling and can beat the mess clock."
    >
      <section className="rounded-card border border-line bg-surface p-5" aria-label="Meal budget">
        <p className="micro text-muted">All-in cart ceiling</p>
        <p className="mt-1.5 font-display text-[40px] font-extrabold leading-none tracking-[-0.04em] text-ink tabular">
          {inr(price)}
        </p>
        <p className="mt-2 text-[13px] leading-relaxed text-ink-2">
          Includes the meal, delivery and taxes. The cart total is checked again before ordering.
        </p>
        <div className="mt-4">
          <Slider
            value={price}
            min={PRICE_MIN}
            max={PRICE_MAX}
            step={PRICE_STEP}
            onChange={setMaxPrice}
            ariaLabel="All-in cart budget in rupees"
            ariaValueText={`${inr(price)} maximum total including fees and taxes`}
          />
          <div className="flex justify-between text-[11px] text-muted" aria-hidden="true">
            <span>{inr(PRICE_MIN)}</span>
            <span>{inr(PRICE_MAX)}+</span>
          </div>
        </div>
      </section>

      <section className="mt-4" aria-label="Diet preference">
        <p className="micro mb-2 text-muted">Diet</p>
        <Segmented
          ariaLabel="Diet preference"
          options={DIET_OPTIONS.map((option) => ({ value: option.value, label: option.label, hint: option.hint }))}
          value={chosenDiet}
          onChange={setDiet}
        />
      </section>

      <section
        className="mt-4 flex items-center justify-between gap-4 rounded-card border border-line bg-surface p-4"
        aria-label="Repeat-meal alerts"
      >
        <div className="min-w-0">
          <p className="text-sm font-semibold text-ink">Nudge on repeats too</p>
          <p className="mt-1 text-[12.5px] leading-snug text-ink-2">
            Off: only dishes on your skip list trigger a nudge. On: we also flag when a dinner shows
            up two or more times this week. Everyday staples like rice never count.
          </p>
        </div>
        <Switch
          checked={repeats}
          onChange={setAvoidRepeats}
          label="Alert me about repeated meals"
        />
      </section>

      <div className="mt-auto pt-6">
        <Button size="lg" fullWidth loading={saving} onClick={() => void save()}>
          Looks right — continue
        </Button>
      </div>
    </OnboardingShell>
  );
}