import { lazy, Suspense, useState, type ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import { ErrorState } from "@/components/feedback/States";
import { Button } from "@/components/ui/Button";
import { errorMessage } from "@/api/client";
import { useSession, useSignOut } from "@/api/queries";
import { useToken } from "@/lib/auth-store";
import { postLoginRoute } from "@/lib/session";

const WelcomePage = lazy(() => import("@/features/auth/WelcomePage"));
const AuthPage = lazy(() => import("@/features/auth/AuthPage"));
const CollegeStep = lazy(() => import("@/features/onboarding/CollegeStep"));
const HostelStep = lazy(() => import("@/features/onboarding/HostelStep"));
const DislikesStep = lazy(() => import("@/features/onboarding/DislikesStep"));
const BudgetStep = lazy(() => import("@/features/onboarding/BudgetStep"));
const NotificationsStep = lazy(() => import("@/features/onboarding/NotificationsStep"));
const SwiggyStep = lazy(() => import("@/features/onboarding/SwiggyStep"));
const RepMenusPage = lazy(() => import("@/features/rep/RepMenusPage"));
const TonightPage = lazy(() => import("@/features/tonight/TonightPage"));
const MenuPage = lazy(() => import("@/features/menu/MenuPage"));
const ActivityPage = lazy(() => import("@/features/activity/ActivityPage"));
const ProfilePage = lazy(() => import("@/features/profile/ProfilePage"));

function RouteFallback() {
  return (
    <div
      role="status"
      aria-live="polite"
      className="mx-auto max-w-[480px] px-5 py-12 text-center text-sm text-muted"
    >
      Loading Mess Mode…
    </div>
  );
}

function RootRoute() {
  const token = useToken();
  const session = useSession();
  if (!token) return <Navigate to="/welcome" replace />;
  if (session.isPending) {
    return (
      <div role="status" className="mx-auto max-w-[480px] px-5 py-12 text-center text-sm text-muted">
        Loading your account…
      </div>
    );
  }
  if (session.isError || !session.data) {
    return <SessionError message={session.error ? errorMessage(session.error) : "Your account couldn't be loaded."} />;
  }
  const destination = postLoginRoute(session.data);
  return destination === "/" ? <TonightPage /> : <Navigate to={destination} replace />;
}

function SessionError({ message }: { message: string }) {
  const clearSession = useSignOut();
  const [signOutError, setSignOutError] = useState<string | null>(null);

  async function switchAccount() {
    setSignOutError(null);
    try {
      await clearSession();
    } catch (error) {
      setSignOutError(errorMessage(error));
    }
  }

  return (
    <div className="mx-auto max-w-[480px] px-5 py-12">
      <ErrorState
        title="Couldn't load your account"
        message={message}
        action={
          <Button size="md" onClick={() => void switchAccount()}>
            Sign out and try another account
          </Button>
        }
      />
      {signOutError ? <p role="alert" className="mt-3 text-center text-sm text-danger">{signOutError}</p> : null}
    </div>
  );
}

function RequireSession({ children }: { children: ReactNode }) {
  return useToken() ? children : <Navigate to="/auth" replace />;
}

export default function AppRouter() {
  return (
    <Suspense fallback={<RouteFallback />}>
      <Routes>
        <Route path="/" element={<RootRoute />} />
        <Route path="/tonight" element={<RequireSession><TonightPage /></RequireSession>} />
        <Route path="/tonight/:nudge" element={<RequireSession><TonightPage /></RequireSession>} />
        <Route path="/welcome" element={<WelcomePage />} />
        <Route path="/auth" element={<AuthPage />} />
        <Route path="/onboarding/college" element={<RequireSession><CollegeStep /></RequireSession>} />
        <Route path="/onboarding/hostel" element={<RequireSession><HostelStep /></RequireSession>} />
        <Route path="/onboarding/dislikes" element={<RequireSession><DislikesStep /></RequireSession>} />
        <Route path="/onboarding/budget" element={<RequireSession><BudgetStep /></RequireSession>} />
        <Route path="/onboarding/notifications" element={<RequireSession><NotificationsStep /></RequireSession>} />
        <Route path="/onboarding/swiggy" element={<RequireSession><SwiggyStep /></RequireSession>} />
        <Route path="/rep" element={<RequireSession><RepMenusPage /></RequireSession>} />
        <Route path="/menu" element={<RequireSession><MenuPage /></RequireSession>} />
        <Route path="/activity" element={<RequireSession><ActivityPage /></RequireSession>} />
        <Route path="/profile" element={<RequireSession><ProfilePage /></RequireSession>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  );
}
