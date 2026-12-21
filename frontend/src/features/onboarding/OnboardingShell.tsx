import { motion, useReducedMotion } from "motion/react";
import type { ReactNode } from "react";
import { useEffect } from "react";
import { useNavigate } from "react-router-dom";

import { ProgressDots } from "@/components/ui/ProgressDots";
import { onboardingRouteFor } from "@/lib/session";

export type OnboardingStep = "college" | "hostel" | "dislikes" | "budget" | "notifications" | "swiggy";

const STEP_ORDER: OnboardingStep[] = ["college", "hostel", "dislikes", "budget", "notifications", "swiggy"];

/** Slide 24px + fade between steps, per the motion spec. */
export function OnboardingShell({
  step,
  eyebrow,
  title,
  subtitle,
  children,
  footer,
  canGoBack = true,
  backTo,
  showProgress = true,
}: {
  step: OnboardingStep;
  eyebrow: string;
  title: string;
  subtitle?: string;
  children: ReactNode;
  footer?: ReactNode;
  canGoBack?: boolean;
  backTo?: string;
  showProgress?: boolean;
}) {
  const navigate = useNavigate();
  const reduceMotion = useReducedMotion();
  const index = STEP_ORDER.indexOf(step);

  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [step]);

  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-[480px] flex-col px-5 pt-5 pb-6 safe-bottom">
      <div className="flex items-center justify-between gap-3">
        {canGoBack && (backTo || index > 0) ? (
          <button
            type="button"
            onClick={() => navigate(backTo ?? onboardingRouteFor(STEP_ORDER[index - 1]))}
            aria-label={backTo ? "Back" : `Back to ${STEP_ORDER[index - 1]} step`}
            className="inline-flex min-h-11 items-center rounded-full px-2 text-sm font-medium text-ink-2 transition-colors hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange"
          >
            ← Back
          </button>
        ) : (
          <span />
        )}
        {showProgress ? <ProgressDots total={STEP_ORDER.length} current={index} /> : null}
      </div>

      <motion.div
        key={step}
        initial={reduceMotion ? { opacity: 0 } : { opacity: 0, x: 24 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ duration: reduceMotion ? 0.12 : 0.24, ease: [0.32, 0.72, 0, 1] }}
        className="flex flex-1 flex-col py-7"
      >
        <p className="micro text-orange">{eyebrow}</p>
        <h1 className="mt-2 font-display text-[28px] font-extrabold leading-[1.06] tracking-[-0.035em] text-ink">
          {title}
        </h1>
        {subtitle ? (
          <p className="mt-2 max-w-[44ch] text-sm leading-relaxed text-ink-2">{subtitle}</p>
        ) : null}
        <div className="mt-6 flex flex-1 flex-col">{children}</div>
      </motion.div>

      {footer ? <div className="pt-2">{footer}</div> : null}
    </div>
  );
}