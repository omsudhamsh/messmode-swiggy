import { motion } from "motion/react";
import { BellRing, Info } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useParams, useSearchParams, Link } from "react-router-dom";

import { errorMessage, type Recommendation } from "@/api/client";
import { useSendFeedback, useHostels, useSession, useSwiggyStatus, useTonight } from "@/api/queries";
import { useDemoAt } from "@/lib/demo-clock";
import { CountdownPill } from "@/components/domain/CountdownPill";
import { MealCard } from "@/components/domain/MealCard";
import { MealSheet } from "@/components/domain/MealSheet";
import { VerdictCard } from "@/components/domain/VerdictCard";
import { EmptyState, ErrorState, OfflineBanner } from "@/components/feedback/States";
import { AppShell } from "@/components/layout/AppShell";
import { SectionLabel } from "@/components/layout/Screen";
import { Skeleton } from "@/components/ui/Skeleton";

function MealCardSkeleton() {
  return (
    <div className="animate-pulse rounded-card border border-line bg-surface p-4" aria-hidden="true">
      <div className="flex justify-between">
        <Skeleton className="h-6 w-20" />
        <Skeleton className="h-5 w-12" />
      </div>
      <Skeleton className="mt-3 h-5 w-3/4" />
      <Skeleton className="mt-2 h-4 w-1/2" />
      <div className="mt-4 flex justify-between border-t border-line pt-3">
        <Skeleton className="h-7 w-24" />
        <Skeleton className="h-7 w-20" />
      </div>
    </div>
  );
}

export function NudgeBanner({ reason }: { reason?: string }) {
  return (
    <motion.aside
      role="status"
      initial={{ opacity: 0, y: -8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ type: "spring", stiffness: 380, damping: 30 }}
      className="flex min-h-12 items-center gap-3 rounded-card border border-gold/50 bg-gold-soft px-4 py-2.5 text-left shadow-soft"
    >
      <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-gold text-ink">
        <BellRing className="size-4" aria-hidden="true" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-[13px] font-semibold text-ink">Opened from your menu-match nudge</span>
        <span className="block text-[11.5px] text-ink-2">{reason ?? "Review tonight's match and meal options."}</span>
      </span>
    </motion.aside>
  );
}

function FeedbackPrompt({ nudgeId }: { nudgeId: string }) {
  const feedback = useSendFeedback();
  const [saved, setSaved] = useState(false);

  function respond(response: "ate_mess" | "skipped") {
    feedback.mutate(
      { nudgeId, response },
      { onSuccess: () => setSaved(true) },
    );
  }

  if (saved) {
    return (
      <p role="status" className="rounded-control bg-forest-soft px-4 py-3 text-sm font-medium text-forest">
        Thanks — your answer helps improve future menu matches.
      </p>
    );
  }

  return (
    <section className="rounded-card border border-line bg-surface p-4" aria-label="Dinner feedback">
      <p className="font-semibold text-ink">What did you decide tonight?</p>
      <p className="mt-1 text-xs text-muted">Your response is private and improves future matching.</p>
      {feedback.isError ? (
        <p role="alert" className="mt-2 text-sm text-danger">{errorMessage(feedback.error)}</p>
      ) : null}
      <div className="mt-3 grid grid-cols-2 gap-2">
        <button
          type="button"
          disabled={feedback.isPending}
          onClick={() => void respond("ate_mess")}
          className="min-h-11 rounded-control border border-line px-3 text-sm font-semibold text-ink hover:border-orange/40 disabled:opacity-60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange"
        >
          Ate at the mess
        </button>
        <button
          type="button"
          disabled={feedback.isPending}
          onClick={() => void respond("skipped")}
          className="min-h-11 rounded-control bg-orange px-3 text-sm font-semibold text-cream hover:bg-orange-deep disabled:opacity-60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange"
        >
          Skipped the mess
        </button>
      </div>
    </section>
  );
}

export default function TonightPage() {
  const { nudge } = useParams();
  const [searchParams] = useSearchParams();
  const [selectedRec, setSelectedRec] = useState<Recommendation | null>(null);
  const session = useSession();
  const demoAt = useDemoAt();
  const user = session.data?.user;
  const noHostel = Boolean(session.data && !session.data.user.hostel_id);
  const hostels = useHostels(session.isSuccess && noHostel);
  const swiggyStatus = useSwiggyStatus(session.isSuccess && Boolean(user?.hostel_id));
  const tonight = useTonight(demoAt, session.isSuccess && Boolean(user?.hostel_id));

  useEffect(
    () => { if (tonight.data?.date) { window.localStorage.setItem("mm-last-tonight", JSON.stringify(tonight.data)); } },
    [tonight.data]
  );

  const openedFromNudge = Boolean(nudge || searchParams.get("nudge"));
  const showNudgeBanner = openedFromNudge && Boolean(tonight.data);

  const content = useMemo(() => {
    if (session.isPending) {
      return (
        <div className="space-y-4" aria-busy="true">
          <Skeleton className="h-8 w-2/3" />
          <Skeleton className="h-40 w-full rounded-card" />
          <MealCardSkeleton />
          <MealCardSkeleton />
        </div>
      );
    }
    if (session.isError) {
      return (
        <ErrorState
          title="Sign in to continue"
          message={errorMessage(session.error)}
          action={ <Link to="/auth" className="inline-flex min-h-11 items-center rounded-control bg-orange px-4 font-semibold text-cream">Sign in</Link> }
        />
      );
    }
    if (noHostel) {
      if (hostels.isPending) {
        return (
          <div className="space-y-4" aria-busy="true">
            <Skeleton className="h-40 w-full rounded-card" />
          </div>
        );
      }
      if (hostels.isError) {
        return (
          <ErrorState
            title="Couldn't load your campus hostels"
            message={errorMessage(hostels.error)}
            onRetry={() => void hostels.refetch()}
          />
        );
      }
      if (!user?.college_id) {
        return (
          <EmptyState
            icon={<Info className="size-6" aria-hidden="true" />}
            title="Choose your college first"
            body="Your college determines which hostel options are available."
            action={
              <Link
                to="/onboarding/college"
                className="inline-flex min-h-11 items-center rounded-control bg-orange px-4 font-semibold text-cream focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange"
              >
                Choose college
              </Link>
            }
          />
        );
      }
      if ((hostels.data?.length ?? 0) === 0) {
        return (
          <EmptyState
            icon={<Info className="size-6" aria-hidden="true" />}
            title="Your hostel isn't listed yet"
            body="Enter the real name of your hostel to continue. We'll assign a closing time, and live Swiggy options can still appear when your campus menu isn't published."
            action={
              <Link
                to="/onboarding/hostel"
                className="inline-flex min-h-11 items-center rounded-control bg-orange px-4 font-semibold text-cream focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange"
              >
                Add hostel
              </Link>
            }
          />
        );
      }
      return (
        <EmptyState
          icon={<Info className="size-6" aria-hidden="true" />}
          title="Pick your hostel first"
          body="Tonight's menu and mess closing time come from your hostel. It takes one tap."
          action={
            <Link
              to="/onboarding/hostel"
              className="inline-flex min-h-11 items-center rounded-control bg-orange px-4 font-semibold text-cream focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange"
            >
              Choose hostel
            </Link>
          }
        />
      );
    }
    if (tonight.isPending) {
      return (
        <div className="space-y-4" aria-busy="true">
          <Skeleton className="h-40 w-full rounded-card" />
          <MealCardSkeleton />
          <MealCardSkeleton />
          <MealCardSkeleton />
        </div>
      );
    }
    if (tonight.isError) {
      return (
        <ErrorState
          title="Couldn't load tonight"
          message={errorMessage(tonight.error)}
          onRetry={() => void tonight.refetch()}
        />
      );
    }

    const data = tonight.data;
    if (!data) return null;

    const recommendations = data.recommendations || [];
    const hasRecs = recommendations.length > 0;
    const hasVerifiedTotals = recommendations.every((rec) => rec.estimated_total != null);
    const recommendationHeading =
      data.verdict === "no_menu"
        ? data.provider_mode === "swiggy" ? "Live Swiggy options" : "Demo options"
        : "Three ways out";
    return (
      <>
        <VerdictCard
          verdict={data.verdict}
          trigger={data.trigger || null}
          closeAt={data.mess_close_at}
          note={data.recommendations_note || ""}
        />
        {data.verdict === "no_menu" && !hasRecs && swiggyStatus.data?.linked === false ? (
          <div className="mt-4 text-center">
            <Link
              to="/onboarding/swiggy"
              className="inline-flex min-h-11 items-center rounded-control bg-orange px-4 font-semibold text-cream focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange"
            >
              Connect Swiggy
            </Link>
          </div>
        ) : null}
        {data.feedback_prompt && data.nudge_id ? (
          <FeedbackPrompt nudgeId={data.nudge_id} />
        ) : null}
        {(data.verdict === "skip" || hasRecs) && recommendations.length > 0 ? (
          <section className="mt-6" aria-label={recommendationHeading}>
            <SectionLabel>{recommendationHeading}</SectionLabel>
            <p className="mb-3 text-xs leading-relaxed text-muted">
              {data.verdict === "no_menu"
                ? "No campus menu is published. These are real Swiggy options priced against your saved all-in cap."
                : hasVerifiedTotals
                ? data.provider_mode === "mock"
                  ? "Estimated totals include delivery and taxes and fit your saved all-in cap."
                  : "Live Swiggy totals include delivery and taxes and fit your saved all-in cap."
                : "Cart totals are checked against your saved all-in cap before you can order."}{" "}
              Review the exact total before ordering.
              {data.provider_mode === "mock"
                ? " Options are from the demo catalog, not live Swiggy availability."
                : " Prices and availability are live from Swiggy."}
            </p>
            <div className="space-y-3">
              {recommendations.map((rec, index) => (
                <MealCard key={rec.id} rec={rec} index={index} onSelect={() => setSelectedRec(rec)} />
              ))}
            </div>
          </section>
        ) : data.verdict === "skip" && !hasRecs ? (
          <div className="mt-6 rounded-card border border-line bg-surface p-4 text-sm text-ink-2">
            {data.recommendations_note ?? "No meals fit your saved all-in budget and dinner timing tonight."}
          </div>
        ) : null}
        {data.verdict === "safe" ? (
          <div className="mt-5 rounded-card border border-line bg-surface/80 p-4 text-center">
            <p>Skipped-list dishes are never shown to restaurants</p>
            <Link to="/menu">See the full week's menu →</Link>
          </div>
        ) : null}
      </>
    );
  }, [
    session.error,
    session.isPending,
    session.isError,
    noHostel,
    hostels,
    tonight,
    swiggyStatus.data?.linked,
    user?.college_id,
    setSelectedRec,
  ]);

  return (
    <AppShell>
      <OfflineBanner />
      <div className="px-5 pt-5 pb-6">
        <header className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            {user?.college_name ? <p className="micro text-orange">{user.college_name}</p> : null}
            <p className="micro text-orange">
              {tonight.data?.date ? new Date(`${tonight.data.date}T12:00:00+05:30`).toLocaleDateString("en-GB", { weekday: "long", timeZone: "Asia/Kolkata" }) : "Tonight"}
            </p>
            <h1 className="mt-1.5 font-display text-[30px] font-extrabold leading-[1.04] tracking-[-0.04em] text-ink">
              Tonight's decision
            </h1>
            <p className="mt-1.5 text-sm text-ink-2">
              {user ? `Hey ${user.display_name.split(" ")[0]} — ` : ""}
              dinner is the call that matters.
            </p>
          </div>
        </header>
        <div className="mt-4">
          <CountdownPill
            closeAt={tonight.data?.mess_close_at ?? "19:30"}
            minutesToClose={tonight.data?.minutes_to_close ?? 0}
            status={tonight.data?.service_status ?? "upcoming"}
          />
        </div>
        {showNudgeBanner ? (
          <div className="mt-4">
            <NudgeBanner reason={tonight.data?.trigger?.reason} />
          </div>
        ) : null}
        <div className="mt-4 space-y-4">{content}</div>
      </div>
{session.data?.user?.id && tonight.data && selectedRec ? (
        <MealSheet
          rec={selectedRec}
          closeAt={tonight.data.mess_close_at ?? "19:30"}
          maxPrice={session.data.user.max_price}
          onClose={() => setSelectedRec(null)}
        />
      ) : null}
    </AppShell>
  );
}