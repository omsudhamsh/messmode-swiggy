import { Building2, CheckCircle2, Clock3, Info } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

import { errorMessage } from "@/api/client";
import { useHostels, useSession, useUpdateMe } from "@/api/queries";
import { EmptyState, ErrorState } from "@/components/feedback/States";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { cn } from "@/lib/cn";
import { formatHhmm } from "@/lib/time";
import { OnboardingShell } from "./OnboardingShell";

export default function HostelStep() {
  const navigate = useNavigate();
  const session = useSession();
  const hostels = useHostels(session.isSuccess);
  const updateMe = useUpdateMe();
  const [selected, setSelected] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const onboarded = Boolean(session.data?.user.onboarded);

  useEffect(() => {
    if (session.data?.user.hostel_id) setSelected(session.data.user.hostel_id);
  }, [session.data?.user.hostel_id]);

  const hostel = useMemo(
    () => hostels.data?.find((h) => h.id === selected) ?? null,
    [hostels.data, selected],
  );

  async function save() {
    if (!selected) {
      setError("Pick your hostel to continue.");
      return;
    }
    setError(null);
    try {
      await updateMe.mutateAsync({ hostel_id: selected, complete_onboarding: false });
      navigate(onboarded ? "/" : "/onboarding/dislikes", { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  const hostelCount = hostels.data?.length ?? 0;

  return (
    <OnboardingShell
      step="hostel"
      eyebrow={onboarded ? "Home base" : "Step 2 of 6 · Home base"}
      title={onboarded ? "Choose your hostel" : "Which hostel do you eat at?"}
      subtitle="Your hostel sets tonight's menu and the mess closing time we race against."
      backTo={onboarded ? "/" : undefined}
      showProgress={!onboarded}
    >
      {error ? (
        <p
          role="alert"
          className="mb-4 rounded-control border border-danger/20 bg-danger-soft px-3.5 py-2.5 text-[13px] font-medium text-danger"
        >
          {error}
        </p>
      ) : null}

      {hostels.isLoading ? (
        <div className="space-y-2.5" aria-busy="true">
          <Skeleton className="h-20 w-full" />
          <Skeleton className="h-20 w-full" />
        </div>
      ) : hostels.isError ? (
        <ErrorState
          title="Couldn't load hostels"
          message={errorMessage(hostels.error)}
          onRetry={() => void hostels.refetch()}
        />
      ) : hostelCount === 0 ? (
        <EmptyState
          icon={<Info className="size-6" aria-hidden="true" />}
          title="Your mess isn't set up yet"
          body={
            onboarded
              ? "Your college doesn't have a mess configured on Mess Mode yet. Your profile and skip list are saved; check back once the campus team publishes a menu."
              : "You can finish your profile now. The campus team can add your hostel and menu later."
          }
          action={
            onboarded ? (
              <Button size="md" variant="secondary" onClick={() => navigate("/profile", { replace: true })}>
                Back to profile
              </Button>
            ) : (
              <Button size="md" onClick={() => navigate("/onboarding/dislikes", { replace: true })}>
                Continue setup
              </Button>
            )
          }
        />
      ) : (
        <fieldset className="space-y-2.5 border-0 p-0">
          <legend className="sr-only">Choose your hostel</legend>
          {hostels.data?.map((item) => {
            const active = item.id === selected;
            return (
              <button
                key={item.id}
                type="button"
                aria-pressed={active}
                onClick={() => {
                  setSelected(item.id);
                  setError(null);
                }}
                className={cn(
                  "flex w-full items-center gap-3.5 rounded-card border bg-surface p-4 text-left transition-[border-color,box-shadow,transform]",
                  "active:scale-[0.99] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange focus-visible:ring-offset-2 focus-visible:ring-offset-cream",
                  active
                    ? "border-orange shadow-[0_0_0_1px_rgba(238,90,18,0.35),0_10px_26px_rgba(238,90,18,0.14)]"
                    : "border-line hover:border-ink/25",
                )}
              >
                <span
                  className={cn(
                    "flex size-11 shrink-0 items-center justify-center rounded-2xl",
                    active ? "bg-orange-soft text-orange-deep" : "bg-ink/[0.06] text-ink-2",
                  )}
                >
                  <Building2 className="size-5" aria-hidden="true" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block font-display text-[16px] font-bold tracking-[-0.02em] text-ink">
                    {item.name}
                  </span>
                  <span className="mt-0.5 block text-[12.5px] text-muted">{item.campus}</span>
                  <span className="mt-1.5 inline-flex items-center gap-1.5 text-[12px] font-medium text-forest">
                    <Clock3 className="size-3.5" aria-hidden="true" />
                    Dinner closes {formatHhmm(item.mess_close_time)}
                  </span>
                </span>
                {active ? (
                  <CheckCircle2 className="size-5 shrink-0 text-orange" aria-hidden="true" />
                ) : null}
              </button>
            );
          })}
        </fieldset>
      )}

      {hostelCount > 0 ? (
        <div className="mt-auto pt-6">
          <Button
            size="lg"
            fullWidth
            disabled={!selected}
            loading={updateMe.isPending}
            onClick={() => void save()}
          >
            {hostel ? `That's me — ${hostel.name}` : "Continue"}
          </Button>
          {!selected ? (
            <p className="mt-2.5 text-center text-[12px] text-muted">
              Choose the hostel linked to your selected college.
            </p>
          ) : null}
        </div>
      ) : null}
    </OnboardingShell>
  );
}