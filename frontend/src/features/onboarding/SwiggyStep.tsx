import { ArrowRight, CheckCircle2, Info, Link2Off, Sparkles } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { errorMessage } from "@/api/client";
import { useSwiggyStart, useSwiggyStatus } from "@/api/queries";
import { Button } from "@/components/ui/Button";
import { OnboardingShell } from "./OnboardingShell";

const BENEFITS = [
  "Real Swiggy menus, prices and ETAs for your campus",
  "Cash on delivery — no card needed in the pilot",
  "One tap to a ready cart; you always confirm before it's placed",
];

export default function SwiggyStep() {
  const navigate = useNavigate();
  const status = useSwiggyStatus();
  const start = useSwiggyStart();
  const [connecting, setConnecting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const linked = Boolean(status.data?.linked);

  async function connect() {
    setConnecting(true);
    setError(null);
    try {
      const result = await start.mutateAsync("/");
      window.location.assign(result.authorize_url);
    } catch (err) {
      setConnecting(false);
      setError(errorMessage(err));
    }
  }

  return (
    <OnboardingShell
      step="swiggy"
      eyebrow="Step 6 of 6 · Optional"
      title="Link Swiggy, or start with our demo menu."
      subtitle="Connecting Swiggy turns tonight's picks into a real order. Skipping it keeps everything working with the seeded campus catalog."
    >
      <div className="rounded-card border border-orange/25 bg-orange-soft/60 p-4">
        <p className="flex items-center gap-1.5 font-display text-[15px] font-bold tracking-[-0.02em] text-ink">
          <Sparkles className="size-4 text-orange" aria-hidden="true" />
          Why link Swiggy?
        </p>
        <ul className="mt-2.5 space-y-2 text-[13px] leading-snug text-ink-2">
          {BENEFITS.map((benefit) => (
            <li key={benefit} className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-forest" aria-hidden="true" />
              {benefit}
            </li>
          ))}
        </ul>
      </div>

      {status.data?.linked ? (
        <p
          role="status"
          className="mt-3 flex items-start gap-2 rounded-control border border-forest/30 bg-forest-soft/60 px-3.5 py-2.5 text-[13px] leading-snug text-forest"
        >
          <CheckCircle2 className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          Swiggy is linked. Continue to tonight&apos;s picks whenever you&apos;re ready.
        </p>
      ) : null}

      {status.data && !status.data.linked && !status.data.oauth_configured ? (
        <p
          role="status"
          className="mt-3 flex items-start gap-2 rounded-control border border-gold/50 bg-gold-soft px-3.5 py-2.5 text-[12.5px] leading-snug text-ink"
        >
          <Info className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          Swiggy sign-in isn&apos;t enabled on this deployment yet. You can link it later from
          Profile — the demo menu works everywhere.
        </p>
      ) : null}

      {error ? (
        <p
          role="alert"
          className="mt-3 rounded-control border border-danger/20 bg-danger-soft px-3.5 py-2.5 text-[12.5px] leading-snug text-danger"
        >
          {error}
        </p>
      ) : null}

      <div className="mt-auto pt-6 space-y-2.5">
        {linked ? (
          <Button size="lg" fullWidth onClick={() => navigate("/", { replace: true })}>
            Continue to tonight
            <ArrowRight className="size-4" aria-hidden="true" />
          </Button>
        ) : (
          <Button size="lg" fullWidth loading={connecting} onClick={() => void connect()}>
            Connect Swiggy
            <ArrowRight className="size-4" aria-hidden="true" />
          </Button>
        )}
        <Button variant="secondary" size="lg" fullWidth onClick={() => navigate("/", { replace: true })}>
          Use the demo menu for now
        </Button>
        <p className="flex items-center justify-center gap-1.5 text-center text-[11px] text-muted">
          <Link2Off className="size-3.5" aria-hidden="true" />
          You can disconnect anytime in Profile. Tokens are encrypted and revoked locally on unlink.
        </p>
      </div>
    </OnboardingShell>
  );
}