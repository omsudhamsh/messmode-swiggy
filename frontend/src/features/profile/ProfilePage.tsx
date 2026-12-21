import { Building2, LogOut, Save, UserRound } from "lucide-react";
import { useEffect, useState } from "react";

import { errorMessage } from "@/api/client";
import { useColleges, useSession, useSignOut, useUpdateMe } from "@/api/queries";
import { ErrorState } from "@/components/feedback/States";
import { AppShell } from "@/components/layout/AppShell";
import { PageHeader } from "@/components/layout/Screen";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Segmented } from "@/components/ui/Segmented";
import { Skeleton } from "@/components/ui/Skeleton";
import { Switch } from "@/components/ui/Switch";
import { useToken } from "@/lib/auth-store";
import { useNavigate } from "react-router-dom";

import { SwiggyCard } from "./SwiggyCard";

const DIET_OPTIONS = [
  { value: "any", label: "Any", hint: "No filter" },
  { value: "veg", label: "Veg", hint: "Only veg meals" },
  { value: "nonveg", label: "Non-veg", hint: "Meat ok" },
] as const;

export default function ProfilePage() {
  const navigate = useNavigate();
  const session = useSession();
  const updateMe = useUpdateMe();
  const signOut = useSignOut();
  const token = useToken();
  const [displayName, setDisplayName] = useState("");
  const [maxPrice, setMaxPrice] = useState(120);
  const [diet, setDiet] = useState<"any" | "veg" | "nonveg">("any");
  const [notifyOptIn, setNotifyOptIn] = useState(false);
  const [collegeId, setCollegeId] = useState("");
  const [collegeQuery, setCollegeQuery] = useState("");
  const [selectedCollegeName, setSelectedCollegeName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [signOutError, setSignOutError] = useState<string | null>(null);
  const colleges = useColleges(collegeQuery, Boolean(token));

  useEffect(() => {
    const user = session.data?.user;
    if (!user) return;
    setDisplayName(user.display_name);
    setMaxPrice(user.max_price);
    setDiet(user.diet as "any" | "veg" | "nonveg");
    setNotifyOptIn(user.notify_opt_in);
    setCollegeId(user.college_id ?? "");
    setSelectedCollegeName(user.college_name ?? "");
  }, [session.data?.user]);

  async function save() {
    const cleanName = displayName.trim();
    if (!cleanName) {
      setError("Enter your name.");
      return;
    }
    if (!Number.isInteger(maxPrice) || maxPrice < 50 || maxPrice > 500) {
      setError("Set a cart ceiling between ₹50 and ₹500.");
      return;
    }
    if (!collegeId) {
      setError("Choose your college.");
      return;
    }
    setError(null);
    try {
      await updateMe.mutateAsync({
        display_name: cleanName,
        college_id: collegeId,
        max_price: maxPrice,
        diet,
        notify_opt_in: notifyOptIn,
        complete_onboarding: false,
      });
      await session.refetch();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function leave() {
    setSignOutError(null);
    try {
      await signOut();
      navigate("/welcome", { replace: true });
    } catch (err) {
      setSignOutError(errorMessage(err));
    }
  }

  const user = session.data?.user;

  return (
    <AppShell>
      <div className="px-5 pt-5 pb-6">
        <PageHeader
          eyebrow={user?.college_name ?? "Your account"}
          title="Profile"
          subtitle="Your account, campus and dinner preferences."
        />

        {session.isPending ? (
          <div className="space-y-3" aria-busy="true">
            <Skeleton className="h-24 w-full" />
            <Skeleton className="h-44 w-full" />
            <Skeleton className="h-44 w-full" />
          </div>
        ) : session.isError || !user ? (
          <ErrorState
            title="Couldn't load your profile"
            message={session.error ? errorMessage(session.error) : "Your profile is unavailable right now."}
            onRetry={() => void session.refetch()}
          />
        ) : (
          <>
            <section className="rounded-card border border-line bg-surface p-4" aria-label="Account identity">
              <div className="flex items-start gap-3">
                <span className="flex size-10 shrink-0 items-center justify-center rounded-2xl bg-orange-soft text-orange-deep">
                  <UserRound className="size-[18px]" aria-hidden="true" />
                </span>
                <div className="min-w-0">
                  <p className="font-semibold text-ink">{user.email}</p>
                  <p className="mt-1 text-xs text-muted">Signed in with your verified Google account</p>
                </div>
              </div>
            </section>

            <SwiggyCard />

            <section className="mt-4 space-y-4 rounded-card border border-line bg-surface p-4" aria-labelledby="profile-details">
              <h2 id="profile-details" className="font-display text-lg font-bold text-ink">Your details</h2>
              <Input
                label="Name"
                autoComplete="name"
                value={displayName}
                onChange={(event) => setDisplayName(event.target.value)}
              />
              <div>
                <label htmlFor="college-search" className="mb-1.5 block text-sm font-medium text-ink">
                  College
                </label>
                <Input
                  id="college-search"
                  type="search"
                  role="combobox"
                  aria-autocomplete="list"
                  aria-controls="profile-college-results"
                  aria-expanded={collegeQuery.trim().length > 0}
                  autoComplete="off"
                  placeholder={user.college_name ?? "Search the college directory"}
                  value={collegeQuery}
                  onChange={(event) => setCollegeQuery(event.target.value)}
                  hint={
                    selectedCollegeName
                      ? `Selected: ${selectedCollegeName}`
                      : "Type a letter, district or state to search."
                  }
                />
                {collegeQuery.trim().length > 0 ? (
                  <div
                    id="profile-college-results"
                    role="listbox"
                    aria-label="College search results"
                    className="mt-2 max-h-56 space-y-1 overflow-y-auto rounded-control border border-line bg-cream/60 p-1"
                  >
                    {colleges.isLoading ? (
                      <p className="px-3 py-2 text-sm text-muted" role="status">Searching…</p>
                    ) : colleges.isError ? (
                      <p className="px-3 py-2 text-sm text-danger" role="alert">{errorMessage(colleges.error)}</p>
                    ) : colleges.data?.length ? (
                      colleges.data.map((college) => (
                        <button
                          key={college.id}
                          type="button"
                          role="option"
                          aria-selected={college.id === collegeId}
                          onClick={() => {
                            setCollegeId(college.id);
                            setSelectedCollegeName(college.name);
                            setCollegeQuery("");
                            setError(null);
                          }}
                          className="flex min-h-11 w-full items-center gap-2 rounded-lg px-3 text-left text-sm hover:bg-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange"
                        >
                          <Building2 className="size-4 shrink-0 text-orange-deep" aria-hidden="true" />
                          <span className="min-w-0 flex-1">
                            <span className="block truncate font-medium text-ink">{college.name}</span>
                            <span className="block truncate text-[11px] text-muted">
                              {[college.district, college.state].filter(Boolean).join(", ")}
                            </span>
                          </span>
                        </button>
                      ))
                    ) : (
                      <p className="px-3 py-2 text-sm text-muted">No colleges found.</p>
                    )}
                  </div>
                ) : null}
                <p className="mt-2 text-[11px] leading-relaxed text-muted">
                  Changing college clears the saved hostel selection, but your account and order history remain.
                </p>
              </div>
              <div className="flex items-center justify-between gap-3 border-t border-line pt-4">
                <div className="min-w-0">
                  <p className="text-sm font-medium text-ink">Hostel</p>
                  <p className="mt-1 text-xs leading-snug text-muted">
                    {user.hostel_id
                      ? `${user.hostel_name ?? "Selected hostel"} · sets tonight's menu and closing time`
                      : "No hostel selected yet."}
                  </p>
                </div>
                <Button
                  variant="secondary"
                  size="sm"
                  className="shrink-0"
                  onClick={() => navigate(user.college_id ? "/onboarding/hostel" : "/onboarding/college")}
                >
                  {user.hostel_id ? "Change" : user.college_id ? "Choose hostel" : "Choose college"}
                </Button>
              </div>
            </section>

            <section className="mt-4 space-y-4 rounded-card border border-line bg-surface p-4" aria-labelledby="meal-preferences">
              <h2 id="meal-preferences" className="font-display text-lg font-bold text-ink">Meal preferences</h2>
              <Input
                label="Maximum all-in cart (₹)"
                type="number"
                min={50}
                max={500}
                step={5}
                inputMode="numeric"
                value={maxPrice}
                onChange={(event) => setMaxPrice(Number(event.target.value))}
              />
              <div>
                <p className="mb-2 text-sm font-medium text-ink">Diet</p>
                <Segmented
                  ariaLabel="Diet preference"
                  options={DIET_OPTIONS.map(({ value, label, hint }) => ({ value, label, hint }))}
                  value={diet}
                  onChange={setDiet}
                />
              </div>
              <div className="flex items-center justify-between gap-4 border-t border-line pt-4">
                <div>
                  <p className="text-sm font-semibold text-ink">Dinner nudges</p>
                  <p className="mt-1 text-xs text-muted">Only when tonight's menu matches your skip list.</p>
                </div>
                <Switch checked={notifyOptIn} onChange={setNotifyOptIn} label="Enable dinner nudges" />
              </div>
            </section>

            {error ? (
              <p role="alert" className="mt-3 rounded-control bg-danger-soft px-3.5 py-2.5 text-sm text-danger">
                {error}
              </p>
            ) : null}
            <Button className="mt-4" size="lg" fullWidth loading={updateMe.isPending} onClick={() => void save()}>
              <Save className="size-4" aria-hidden="true" />
              Save profile
            </Button>

            <Button className="mt-3" variant="secondary" size="lg" fullWidth onClick={() => void leave()}>
              <LogOut className="size-4" aria-hidden="true" />
              Sign out
            </Button>
            {signOutError ? (
              <p role="alert" className="mt-2 text-center text-sm text-danger">{signOutError}</p>
            ) : null}
          </>
        )}
      </div>
    </AppShell>
  );
}
