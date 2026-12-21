import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { lazy, Suspense } from "react";

import "@fontsource-variable/archivo";
import "@fontsource-variable/inter";
import "@fontsource-variable/jetbrains-mono";
import "@fontsource/instrument-serif";
import "@/styles/globals.css";

import AppRouter from "@/router";
import { SeoManager } from "@/components/SeoManager";
import { IntegrationNotice } from "@/components/feedback/IntegrationNotice";
import { Toaster } from "@/components/ui/Toaster";

const ClerkRoot = lazy(() => import("@/lib/ClerkRoot"));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      refetchOnWindowFocus: false,
    },
  },
});

const publishableKey = import.meta.env.VITE_CLERK_PUBLISHABLE_KEY?.trim();

const container = document.getElementById("root") as HTMLElement;
if (container) {
  const routes = (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <SeoManager />
        <IntegrationNotice />
        <AppRouter />
        <Toaster />
      </BrowserRouter>
    </QueryClientProvider>
  );

  createRoot(container).render(
    publishableKey ? (
      <Suspense
        fallback={
          <div role="status" className="mx-auto max-w-[480px] px-5 py-12 text-center text-sm text-muted">
            Loading Mess Mode…
          </div>
        }
      >
        <ClerkRoot publishableKey={publishableKey}>{routes}</ClerkRoot>
      </Suspense>
    ) : (
      routes
    ),
  );
}
