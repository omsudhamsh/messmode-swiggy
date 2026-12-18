import { motion, useReducedMotion } from "motion/react";
import { ArrowRight, BellRing, Camera, CheckCircle2, Clock3, ShieldCheck } from "lucide-react";
import { Navigate, useNavigate } from "react-router-dom";

import { Wordmark } from "@/components/layout/AppShell";
import { Button } from "@/components/ui/Button";
import { useToken } from "@/lib/auth-store";

const PROOF = [
  { figure: "72%", copy: "dislike four or more mess meals a week" },
  { figure: "66%", copy: "decide dinner in under 30 minutes" },
  { figure: "56%", copy: "want a nudge only when it matters" },
];

const STEPS = [
  { icon: Camera, title: "Menu, snapped", copy: "Your mess rep photographs the week's board." },
  { icon: BellRing, title: "90-min match", copy: "We check tonight against the dishes you skip." },
  { icon: Clock3, title: "Three ways out", copy: "Meals that reach you before the mess closes." },
];

export default function WelcomePage() {
  const token = useToken();
  const navigate = useNavigate();
  const reduceMotion = useReducedMotion();
  if (token) return <Navigate to="/" replace />;

  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-[480px] flex-col px-5 pt-6 pb-8 safe-bottom">
      <header className="flex items-center justify-between">
        <Wordmark />
        <span className="micro rounded-full border border-line bg-surface px-2.5 py-1.5 text-muted">
          Campus-by-campus
        </span>
      </header>

      <main className="flex flex-1 flex-col justify-center py-10">
        <motion.div
          initial={reduceMotion ? { opacity: 0 } : { opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: reduceMotion ? 0.12 : 0.4, ease: [0.32, 0.72, 0, 1] }}
        >
          <p className="micro text-orange">Mess Mode</p>
          <h1 className="mt-2.5 font-display text-[38px] font-extrabold leading-[1.02] tracking-[-0.045em] text-ink">
            We know what&apos;s for dinner before you decide to{" "}
            <span className="font-serif text-[42px] font-normal italic tracking-[-0.01em] text-orange-deep">
              skip it.
            </span>
          </h1>
          <p className="mt-4 max-w-[42ch] text-[15px] leading-relaxed text-ink-2">
            One nudge 90 minutes before dinner when the hostel mess serves a dish you&apos;d rather skip — with three
            meals that can reach you before the gates close.
          </p>
        </motion.div>

        <div className="mt-7 grid grid-cols-3 gap-2">
          {PROOF.map((item, index) => (
            <motion.div
              key={item.figure}
              initial={reduceMotion ? { opacity: 0 } : { opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{
                duration: reduceMotion ? 0.12 : 0.32,
                delay: reduceMotion ? 0 : 0.12 + index * 0.06,
                ease: [0.32, 0.72, 0, 1],
              }}
              className="rounded-2xl border border-line bg-surface/85 px-3 py-3"
            >
              <p className="font-display text-[22px] font-extrabold leading-none tracking-[-0.03em] text-orange">
                {item.figure}
              </p>
              <p className="mt-1.5 text-[11px] leading-snug text-ink-2">{item.copy}</p>
            </motion.div>
          ))}
        </div>

        <div className="mt-7 rounded-card border border-line bg-surface/80 p-4">
          <p className="micro text-muted">How it works</p>
          <ol className="mt-3 space-y-3">
            {STEPS.map(({ icon: Icon, title, copy }, index) => (
              <li key={title} className="flex items-start gap-3">
                <span className="relative flex size-9 shrink-0 items-center justify-center rounded-xl bg-orange-soft text-orange-deep">
                  <Icon className="size-4" aria-hidden="true" />
                  <span className="absolute -left-1 -top-1 flex size-4 items-center justify-center rounded-full bg-ink text-[9px] font-bold text-cream">
                    {index + 1}
                  </span>
                </span>
                <span className="min-w-0">
                  <span className="block text-sm font-semibold text-ink">{title}</span>
                  <span className="mt-0.5 block text-[12.5px] leading-snug text-muted">{copy}</span>
                </span>
              </li>
            ))}
          </ol>
        </div>
      </main>

      <footer className="space-y-3">
        <Button size="lg" fullWidth onClick={() => navigate("/auth")}>
          Find tonight&apos;s way out
          <ArrowRight className="size-4" aria-hidden="true" />
        </Button>
        <p className="flex items-center justify-center gap-1.5 text-center text-[11px] text-muted">
          <ShieldCheck className="size-3.5" aria-hidden="true" />
          Your dislikes stay private. COD only in this pilot.
        </p>
        <p className="flex items-center justify-center gap-1.5 text-center text-[11px] text-muted">
          <CheckCircle2 className="size-3.5 text-forest" aria-hidden="true" />
          One tap to a ready cart — you always confirm before placing.
        </p>
      </footer>
    </div>
  );
}
