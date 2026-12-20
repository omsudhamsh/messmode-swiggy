import { SignIn } from "@clerk/react";
import { ArrowLeft, ShieldCheck, UserRound, UtensilsCrossed } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";

import { errorMessage } from "@/api/client";
import { useAuthConfig, useDevSignIn } from "@/api/queries";
import { ErrorState } from "@/components/feedback/States";
import { Wordmark } from "@/components/layout/AppShell";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Skeleton } from "@/components/ui/Skeleton";
import { useToken } from "@/lib/auth-store";
import { validateInstitutionalEmail } from "@/lib/institutional-email";
import { postLoginRoute } from "@/lib/session";

const clerkConfigured = Boolean(import.meta.env.VITE_CLERK_PUBLISHABLE_KEY?.trim());

const DEMO_ACCOUNTS = [
  {
    email: "aarav@cmrcet.demo",
    name: "Aarav",
    role: "Student demo",
    blurb: "Sees tonight's skip verdict and orders in one tap.",
    icon: UserRound,
  },
  {
    email: "rep@cmrcet.demo",
    name: "Meera",
    role: "Mess rep",
    blurb: "Uploads the weekly menu, reviews OCR and publishes.",
    icon: UtensilsCrossed,
  },
  {
    email: "admin@cmrcet.demo",
    name: "Pilot admin",
    role: "Admin",
    blurb: "Funnel, MCP call trace and nudge job history.",
    icon: ShieldCheck,
  },
] as const;

export default function AuthPage() {
  const token = useToken();
  const navigate = useNavigate();
  const config = useAuthConfig();
  const devSignIn = useDevSignIn();
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);

  if (token) return <Navigate to="/" replace />;

  async function finishDevSignIn(targetEmail: string, displayName?: string) {
    setError(null);
    try {
      const boot = await devSignIn.mutateAsync({ email: targetEmail, displayName });
      navigate(postLoginRoute(boot), { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function handleDevSubmit(event: FormEvent) {
    event.preventDefault();
    const validation = validateInstitutionalEmail(email);
    if (!validation.valid) {
      setError(validation.error);
      return;
    }
    await finishDevSignIn(validation.normalizedEmail);
  }

  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-[480px] flex-col px-5 pt-5 pb-8 safe-bottom">
      <header className="flex items-center justify-between">
        <button
          type="button"
          onClick={() => navigate("/welcome")}
          aria-label="Back to welcome"
          className="inline-flex size-11 items-center justify-center rounded-full border border-line bg-surface text-ink transition-colors hover:border-ink/25 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange"
        >
          <ArrowLeft className="size-[18px]" aria-hidden="true" />
        </button>
        <Wordmark compact />
      </header>

      <main className="flex flex-1 flex-col justify-center py-8">
        {config.isLoading ? (
          <div className="space-y-3" aria-busy="true">
            <Skeleton className="h-8 w-3/4" />
            <Skeleton className="h-4 w-full" />
            <Skeleton className="h-12 w-full" />
          </div>
        ) : config.isError ? (
          <ErrorState
            title="Can't reach Mess Mode"
            message="Check that the API is running, then try again."
            onRetry={() => void config.refetch()}
          />
        ) : (
          <>
            <p className="micro text-orange">Student sign-in</p>
            <h1 className="mt-2 font-display text-[30px] font-extrabold leading-[1.06] tracking-[-0.035em] text-ink">
              Continue with your campus Google account.
            </h1>
            <p className="mt-2 max-w-[40ch] text-sm leading-relaxed text-ink-2">
              Use a verified address ending in <span className="font-semibold">.ac.in</span> or{" "}
              <span className="font-semibold">.edu.in</span>. Your account keeps your profile and order history
              together.
            </p>

            {error ? (
              <p
                role="alert"
                className="mt-4 rounded-control border border-danger/20 bg-danger-soft px-3.5 py-2.5 text-[13px] font-medium text-danger"
              >
                {error}
              </p>
            ) : null}

            {clerkConfigured ? (
              <>
                <div className="mt-6">
                  <SignIn
                    routing="hash"
                    forceRedirectUrl="/"
                    fallbackRedirectUrl="/"
                    signUpForceRedirectUrl="/"
                    signUpFallbackRedirectUrl="/"
                  />
                </div>
                <p className="mt-4 rounded-control border border-gold/50 bg-gold-soft px-3.5 py-3 text-[12px] leading-relaxed text-ink-2">
                  The college directory is AICTE-based. Selecting a college is self-reported; an academic email
                  suffix does not independently prove enrollment there.
                </p>
              </>
            ) : config.data?.dev_login_enabled ? (
              <>
                <form onSubmit={handleDevSubmit} className="mt-6 space-y-4" noValidate>
                  <Input
                    label="Campus email"
                    type="email"
                    inputMode="email"
                    autoComplete="email"
                    placeholder="you@college.ac.in"
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    hint="Use your college email ending in .ac.in or .edu.in."
                  />
                  <Button type="submit" size="lg" fullWidth loading={devSignIn.isPending}>
                    Continue
                  </Button>
                </form>

                <div className="my-6 flex items-center gap-3" aria-hidden="true">
                  <span className="h-px flex-1 bg-line" />
                  <span className="micro text-muted">Or try a demo account</span>
                  <span className="h-px flex-1 bg-line" />
                </div>

                <ul className="space-y-2.5">
                  {DEMO_ACCOUNTS.map((account) => {
                    const Icon = account.icon;
                    return (
                      <li key={account.email}>
                        <button
                          type="button"
                          disabled={devSignIn.isPending}
                          onClick={() => void finishDevSignIn(account.email)}
                          className="flex w-full items-center gap-3 rounded-card border border-line bg-surface p-3.5 text-left transition-[border-color,transform] hover:border-orange/40 active:scale-[0.99] disabled:opacity-60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange focus-visible:ring-offset-2 focus-visible:ring-offset-cream"
                        >
                          <span className="flex size-10 shrink-0 items-center justify-center rounded-2xl bg-orange-soft text-orange-deep">
                            <Icon className="size-[18px]" aria-hidden="true" />
                          </span>
                          <span className="min-w-0 flex-1">
                            <span className="flex flex-wrap items-baseline gap-x-2">
                              <span className="font-display text-[15px] font-bold tracking-[-0.02em] text-ink">
                                {account.name}
                              </span>
                              <span className="micro text-orange-deep">{account.role}</span>
                            </span>
                            <span className="mt-0.5 block text-[12.5px] leading-snug text-muted">
                              {account.blurb}
                            </span>
                          </span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </>
            ) : (
              <div className="mt-6 rounded-card border border-dashed border-line bg-surface/70 p-5 text-sm leading-relaxed text-ink-2">
                Google sign-in isn&apos;t configured. Set{" "}
                <code className="font-mono text-[12px] text-ink">VITE_CLERK_PUBLISHABLE_KEY</code> and configure
                Clerk with Google OAuth, then set the backend auth mode to{" "}
                <code className="font-mono text-[12px] text-ink">clerk</code> or{" "}
                <code className="font-mono text-[12px] text-ink">dual</code>.
              </div>
            )}
          </>
        )}
      </main>

      <p className="flex items-center justify-center gap-1.5 text-center text-[11px] leading-relaxed text-muted">
        <ShieldCheck className="size-3.5 shrink-0" aria-hidden="true" />
        Your account stays private. Order history is saved in Mess Mode and linked to your verified email.
      </p>
    </div>
  );
}
