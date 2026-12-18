import { BellRing, CheckCircle2, Clock3, Inbox } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { useSession, useUpdateMe } from "@/api/queries";
import { Button, ButtonLink } from "@/components/ui/Button";
import { Switch } from "@/components/ui/Switch";
import { notificationPermission } from "@/lib/push";
import { OnboardingShell } from "./OnboardingShell";

export default function NotificationsStep() {
  const navigate = useNavigate();
  const session = useSession();
  const updateMe = useUpdateMe();

  const initialOptIn = session.data?.user.notify_opt_in ?? true;
  const [optIn, setOptIn] = useState(initialOptIn);
  const [saving, setSaving] = useState(false);

  const permission = notificationPermission();

  async function next() {
    setSaving(true);
    try {
      if ((session.data?.user.notify_opt_in ?? false) !== optIn) {
        await updateMe.mutateAsync({ notify_opt_in: optIn, complete_onboarding: true });
      }
      navigate("/onboarding/swiggy", { replace: true });
    } finally {
      setSaving(false);
    }
  }

  return (
    <OnboardingShell
      step="notifications"
      eyebrow="Step 5 of 6 · The dinner nudge"
      title="One alert, only when it matters."
      subtitle="We check tonight's mess against your skip list 90 minutes before dinner service. If nothing matches, we stay quiet — no daily spam, promise."
    >
      <div className="rounded-card border border-line bg-surface p-4">
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <p className="text-sm font-semibold text-ink">Enable the dinner nudge</p>
            <p className="mt-1 text-[12.5px] leading-snug text-ink-2">
              Push on this device when supported; email and your in-app inbox as backup.
            </p>
          </div>
          <Switch checked={optIn} onChange={setOptIn} label="Enable the dinner nudge" />
        </div>
        <ul className="mt-4 space-y-2.5 border-t border-line pt-4 text-[12.5px] leading-snug text-ink-2">
          <li className="flex items-start gap-2">
            <Clock3 className="mt-0.5 size-4 shrink-0 text-orange" aria-hidden="true" />
            One message per dinner, sent at 5:30 PM IST for the CMR 7:00 PM dinner service.
          </li>
          <li className="flex items-start gap-2">
            <BellRing className="mt-0.5 size-4 shrink-0 text-orange" aria-hidden="true" />
            {optIn
              ? "Only fires when a trigger dish or a repeat is on tonight's menu."
              : "You'll still find the verdict in your in-app inbox each evening."}
          </li>
          <li className="flex items-start gap-2">
            <Inbox className="mt-0.5 size-4 shrink-0 text-orange" aria-hidden="true" />
            Every nudge lands in the inbox tab even if push is off.
          </li>
        </ul>
      </div>

      {optIn && permission === "denied" ? (
        <p
          role="status"
          className="mt-3 rounded-control border border-gold/50 bg-gold-soft px-3.5 py-2.5 text-[12.5px] leading-snug text-ink"
        >
          Notifications are blocked in your browser settings. Your in-app inbox still works — you can
          re-enable push later from Profile.
        </p>
      ) : null}

      {optIn && permission === "unsupported" ? (
        <p
          role="status"
          className="mt-3 rounded-control border border-gold/50 bg-gold-soft px-3.5 py-2.5 text-[12.5px] leading-snug text-ink"
        >
          This browser can&apos;t do web push. Your in-app inbox covers everything, and email backup
          works when configured.
        </p>
      ) : null}

      <p className="mt-3 flex items-start gap-2 text-[12px] leading-snug text-muted">
        <CheckCircle2 className="mt-0.5 size-3.5 shrink-0 text-forest" aria-hidden="true" />
        The actual permission popup appears the first time a nudge is ready — never on random taps.
      </p>

      <div className="mt-auto pt-6 space-y-2.5">
        <Button size="lg" fullWidth loading={saving} onClick={() => void next()}>
          {optIn ? "Sounds fair — continue" : "Keep it quiet — continue"}
        </Button>
        <ButtonLink to="/" variant="ghost" size="sm" fullWidth className="justify-center">
          Skip onboarding for now
        </ButtonLink>
      </div>
    </OnboardingShell>
  );
}