import { motion, useReducedMotion } from "motion/react";
import { CheckCircle2, Info, Utensils } from "lucide-react";

import type { Trigger } from "@/api/client";
import { TriggerChip, TriggerMetaChip } from "./TriggerChip";
import { formatHhmm } from "@/lib/time";

export function VerdictCard({
  verdict,
  trigger,
  closeAt,
  note,
}: {
  verdict: "skip" | "safe" | "no_menu";
  trigger: Trigger | null;
  closeAt: string;
  note?: string | null;
}) {
  const reduceMotion = useReducedMotion();
  const motionProps = reduceMotion
    ? { initial: { opacity: 0 }, animate: { opacity: 1 } }
    : { initial: { opacity: 0, scale: 0.98 }, animate: { opacity: 1, scale: 1 } };

  if (verdict === "no_menu") {
    return (
      <motion.section
        {...motionProps}
        transition={{ duration: reduceMotion ? 0.12 : 0.3, ease: "easeOut" }}
        className="rounded-card border border-dashed border-line bg-surface/75 p-5"
        aria-labelledby="verdict-heading"
      >
        <div className="flex items-center gap-2">
          <span className="flex size-9 items-center justify-center rounded-full bg-ink/[0.06] text-ink-2">
            <Utensils className="size-4" aria-hidden="true" />
          </span>
          <p className="micro text-muted">Verdict pending</p>
        </div>
        <h2
          id="verdict-heading"
          className="mt-3 font-display text-[24px] font-extrabold leading-[1.1] tracking-[-0.03em] text-ink"
        >
          The menu isn&apos;t up yet. We&apos;ll check again at 5 PM.
        </h2>
        <p className="mt-2 text-sm leading-relaxed text-ink-2">
          {note ??
            `Your mess rep publishes the week's menu by 5 PM. Once it lands, this page shows the verdict and three meals that can reach you before the mess closes at ${formatHhmm(closeAt)}.`}
        </p>
      </motion.section>
    );
  }

  if (verdict === "safe") {
    return (
      <motion.section
        {...motionProps}
        transition={{ duration: reduceMotion ? 0.12 : 0.3, ease: "easeOut" }}
        className="overflow-hidden rounded-card border border-forest/20 bg-forest-soft/70 p-5"
        aria-labelledby="verdict-heading"
      >
        <div className="flex items-center gap-2 text-forest">
          <CheckCircle2 className="size-5" aria-hidden="true" />
          <p className="micro text-forest">Good news</p>
        </div>
        <h2
          id="verdict-heading"
          className="mt-2.5 font-display text-[28px] font-extrabold leading-[1.06] tracking-[-0.035em] text-forest"
        >
          Mess is safe tonight.
        </h2>
        <p className="mt-2 max-w-[42ch] text-sm leading-relaxed text-forest/90">
          Nothing on tonight&apos;s dinner menu matches your skip list or repeats this week.
          Enjoy the mess — we&apos;ll only nudge when it matters.
        </p>
        <p className="mt-3 flex items-center gap-1.5 text-xs font-medium text-forest/75">
          <Info className="size-3.5" aria-hidden="true" />
          Dinner closes at {formatHhmm(closeAt)}.
        </p>
      </motion.section>
    );
  }

  return (
    <motion.section
      {...motionProps}
      transition={{ duration: reduceMotion ? 0.12 : 0.3, ease: "easeOut" }}
      className="relative overflow-hidden rounded-card border border-orange/25 bg-orange-soft/80 p-5"
      aria-labelledby="verdict-heading"
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-10 -top-12 size-40 rounded-full bg-orange/10 blur-2xl"
      />
      <p className="micro text-orange-deep">Tonight&apos;s verdict</p>
      <h2
        id="verdict-heading"
        className="mt-2 font-display text-[30px] font-extrabold leading-[1.03] tracking-[-0.04em] text-ink"
      >
        Skip tonight?{" "}
        <span className="font-serif text-[34px] font-normal italic tracking-[-0.01em] text-orange-deep">
          Likely yes.
        </span>
      </h2>
      {trigger ? (
        <>
          <p className="mt-2.5 max-w-[44ch] text-sm leading-relaxed text-ink-2">{trigger.reason}.</p>
          <div className="mt-3.5 flex flex-wrap gap-2">
            {trigger.dishes.map((dish) => (
              <TriggerChip key={dish.id} type={trigger.type} name={dish.name} />
            ))}
            <TriggerMetaChip type={trigger.type} />
          </div>
        </>
      ) : null}
      <p className="mt-4 border-t border-orange/15 pt-3 text-[11px] font-medium text-orange-deep/80">
        Dinner closes at {formatHhmm(closeAt)}. Three ways out are below.
      </p>
    </motion.section>
  );
}
