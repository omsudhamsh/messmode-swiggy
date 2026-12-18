import { Building2, CheckCircle2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { errorMessage } from "@/api/client";
import { useColleges, useSession, useUpdateMe } from "@/api/queries";
import { ErrorState } from "@/components/feedback/States";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Skeleton } from "@/components/ui/Skeleton";
import { cn } from "@/lib/cn";
import { postLoginRoute } from "@/lib/session";
import { OnboardingShell } from "./OnboardingShell";

export default function CollegeStep() {
  const navigate = useNavigate();
  const session = useSession();
  const updateMe = useUpdateMe();
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string | null>(session.data?.user.college_id ?? null);
  const [error, setError] = useState<string | null>(null);
  const colleges = useColleges(query, session.isSuccess);

  useEffect(() => {
    if (session.data?.user.college_id) setSelected(session.data.user.college_id);
  }, [session.data?.user.college_id]);

  async function save() {
    if (!selected) {
      setError("Choose your college to continue.");
      return;
    }
    setError(null);
    try {
      await updateMe.mutateAsync({ college_id: selected, complete_onboarding: false });
      const refreshed = await session.refetch();
      if (refreshed.data) navigate(postLoginRoute(refreshed.data), { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <OnboardingShell
      step="college"
      eyebrow="Step 1 of 6 · Your campus"
      title="Which college do you attend?"
      subtitle="This sets your campus name and helps us show the right mess options."
      canGoBack={false}
    >
      <Input
        label="Search the AICTE directory"
        id="college-search"
        type="search"
        autoComplete="off"
        placeholder="College, district or state"
        value={query}
        onChange={(event) => {
          setQuery(event.target.value);
          setError(null);
        }}
      />

      {error ? (
        <p role="alert" className="mt-3 rounded-control bg-danger-soft px-3.5 py-2.5 text-[13px] text-danger">
          {error}
        </p>
      ) : null}

      <div className="mt-4 min-h-48">
        {query.trim().length < 2 ? (
          <p className="rounded-card border border-dashed border-line bg-surface/70 p-4 text-sm text-muted">
            Type at least two characters to search.
          </p>
        ) : colleges.isLoading ? (
          <div className="space-y-2.5" aria-busy="true">
            <Skeleton className="h-[76px] w-full" />
            <Skeleton className="h-[76px] w-full" />
            <Skeleton className="h-[76px] w-full" />
          </div>
        ) : colleges.isError ? (
          <ErrorState
            title="Couldn't search colleges"
            message={errorMessage(colleges.error)}
            onRetry={() => void colleges.refetch()}
          />
        ) : colleges.data?.length ? (
          <ul className="space-y-2.5" aria-label="College search results">
            {colleges.data.map((college) => {
              const active = college.id === selected;
              return (
                <li key={college.id}>
                  <button
                    type="button"
                    aria-pressed={active}
                    onClick={() => {
                      setSelected(college.id);
                      setError(null);
                    }}
                    className={cn(
                      "flex min-h-[76px] w-full items-center gap-3 rounded-card border bg-surface p-3.5 text-left transition-colors",
                      "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange",
                      active ? "border-orange shadow-[0_0_0_1px_rgba(238,90,18,0.28)]" : "border-line hover:border-ink/25",
                    )}
                  >
                    <span
                      className={cn(
                        "flex size-10 shrink-0 items-center justify-center rounded-2xl",
                        active ? "bg-orange-soft text-orange-deep" : "bg-ink/[0.06] text-ink-2",
                      )}
                    >
                      <Building2 className="size-[18px]" aria-hidden="true" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-[13px] font-semibold leading-snug text-ink">{college.name}</span>
                      <span className="mt-1 block text-[11.5px] text-muted">
                        {[college.district, college.state].filter(Boolean).join(", ")}
                      </span>
                    </span>
                    {active ? <CheckCircle2 className="size-5 shrink-0 text-orange" aria-hidden="true" /> : null}
                  </button>
                </li>
              );
            })}
          </ul>
        ) : (
          <p className="rounded-card border border-dashed border-line bg-surface/70 p-4 text-sm text-muted">
            No matches found. Try the official college name, district or state.
          </p>
        )}
      </div>

      <p className="mt-3 text-[11.5px] leading-relaxed text-muted">
        Directory entries are based on AICTE dashboard disclosures and may not cover every institution. College
        selection is self-reported and doesn&apos;t verify enrollment.
      </p>

      <div className="mt-auto pt-6">
        <Button
          size="lg"
          fullWidth
          disabled={!selected}
          loading={updateMe.isPending}
          onClick={() => void save()}
        >
          Continue with selected college
        </Button>
      </div>
    </OnboardingShell>
  );
}
