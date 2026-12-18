import { useState, type ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import WelcomePage from "@/features/auth/WelcomePage";
import AuthPage from "@/features/auth/AuthPage";
import CollegeStep from "@/features/onboarding/CollegeStep";
import HostelStep from "@/features/onboarding/HostelStep";
import DislikesStep from "@/features/onboarding/DislikesStep";
import BudgetStep from "@/features/onboarding/BudgetStep";
import NotificationsStep from "@/features/onboarding/NotificationsStep";
import SwiggyStep from "@/features/onboarding/SwiggyStep";
import RepMenusPage from "@/features/rep/RepMenusPage";
import TonightPage from "@/features/tonight/TonightPage";
import MenuPage from "@/features/menu/MenuPage";
import ActivityPage from "@/features/activity/ActivityPage";
import ProfilePage from "@/features/profile/ProfilePage";
import { ErrorState } from "@/components/feedback/States";
import { Button } from "@/components/ui/Button";
import { errorMessage } from "@/api/client";
import { useSession, useSignOut } from "@/api/queries";
import { useToken } from "@/lib/auth-store";
import { postLoginRoute } from "@/lib/session";

function RootRoute() {
  const token = useToken();
  const session = useSession();
  if (!token) return <Navigate to="/welcome" replace />;
  if (session.isPending) {
    return <div className="mx-auto max-w-[480px] px-5 py-12 text-center text-sm text-muted">Loading your account…</div>;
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
    <Routes>
      <Route path="/" element={<RootRoute />} />
      <Route path="/tonight" element={<RootRoute />} />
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
  );
}
