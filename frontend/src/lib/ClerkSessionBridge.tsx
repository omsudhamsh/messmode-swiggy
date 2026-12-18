import { useAuth, useClerk } from "@clerk/react";
import { useEffect, type ReactNode } from "react";

import { setAuthProvider, setToken } from "@/lib/auth-store";

export function ClerkSessionBridge({ children }: { children: ReactNode }) {
  const { getToken, isLoaded, isSignedIn } = useAuth();
  const { signOut } = useClerk();

  useEffect(() => {
    setAuthProvider(
      async () => getToken(),
      async () => {
        await signOut();
      },
    );
    return () => setAuthProvider(null, null);
  }, [getToken, signOut]);

  useEffect(() => {
    if (!isLoaded) return;
    setToken(isSignedIn ? "clerk-session" : null, false);
  }, [isLoaded, isSignedIn]);

  return children;
}
