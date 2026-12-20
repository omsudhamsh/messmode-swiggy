import { Building2, CheckCircle2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { errorMessage } from "@/api/client";
import { useColleges, useSession, useUpdateMe } from "@/api/queries";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { cn } from "@/lib/cn";
import { postLoginRoute } from "@/lib/session";
import { OnboardingShell } from "./OnboardingShell";

export default function CollegeStep() {
  const navigate = useNavigate();
  const session = useSession();
  const updateMe = useUpdateMe();
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string | null>(session.data?.user.college_id ?? null);
  const [selectedName, setSelectedName] = useState(session.data?.user.college_name ?? "");
  const [error, setError] = useState<string | null>(null);
  const colleges = useColleges(query, session.isSuccess);

  useEffect(() => {
    if (session.data?.user.college_id) {
      setSelected(session.data.user.college_id);
      setSelectedName(session.data.user.college_name ?? "");
    }
  }, [session.data?.user.college_id, session.data?.user.college_name]);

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
      <div className="relative z-20">
        <Input
          label="Search the AICTE directory"
          id="college-search"
          type="search"
          role="combobox"
          aria-autocomplete="list"
          aria-controls="college-search-results"
          aria-expanded={query.trim().length > 0}
          autoComplete="off"
          placeholder="College, district or state"
          value={query}
          hint={
            query.trim()
              ? "Results update as you type."
              : selectedName
                ? `Selected: ${selectedName}`
                : "Type a letter to search."
          }
          onChange={(event) => {
            setQuery(event.target.value);
            setError(null);
          }}
        />
        {query.trim().length > 0 ? (
          <div
            id="college-search-results"
            role="listbox"
            aria-label="College search results"
            className="absolute inset-x-0 top-full mt-2 max-h-64 overflow-y-auto rounded-card border border-line bg-surface p-1 shadow-lg"
          >
            {colleges.isLoading ? (
              <p className="px-3 py-2 text-sm text-muted" role="status">Searching colleges…</p>
            ) : colleges.isError ? (
              <div className="px-3 py-2">
                <p className="text-sm text-danger" role="alert">{errorMessage(colleges.error)}</p>
                <button
                  type="button"
                  className="mt-2 text-sm font-semibold text-orange-deep underline"
                  onClick={() => void colleges.refetch()}
                >
                  Try again
                </button>
              </div>
            ) : colleges.data?.length ? (
              colleges.data.map((college) => (
                <button
                  key={college.id}
                  type="button"
                  role="option"
                  aria-selected={college.id === selected}
                  onClick={() => {
                    setSelected(college.id);
                    setSelectedName(college.name);
                    setQuery("");
                    setError(null);
                  }}
                  className={cn(
                    "flex min-h-11 w-full items-center gap-2 rounded-lg px-3 text-left hover:bg-cream focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange",
                    college.id === selected && "bg-orange-soft",
                  )}
                >
                  <Building2 className="size-4 shrink-0 text-orange-deep" aria-hidden="true" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-semibold text-ink">{college.name}</span>
                    <span className="block truncate text-[11px] text-muted">
                      {[college.district, college.state].filter(Boolean).join(", ")}
                    </span>
                  </span>
                  {college.id === selected ? <CheckCircle2 className="size-4 text-orange" aria-hidden="true" /> : null}
                </button>
              ))
            ) : (
              <p className="px-3 py-2 text-sm text-muted">
                No matches found. Try the college name, district or state.
              </p>
            )}
          </div>
        ) : null}
      </div>

      {error ? (
        <p role="alert" className="mt-3 rounded-control bg-danger-soft px-3.5 py-2.5 text-[13px] text-danger">
          {error}
        </p>
      ) : null}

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
