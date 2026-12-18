import { ClerkProvider } from "@clerk/react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import "@fontsource-variable/archivo";
import "@fontsource-variable/inter";
import "@fontsource-variable/jetbrains-mono";
import "@fontsource/instrument-serif";
import "@/styles/globals.css";

import AppRouter from "@/router";
import { Toaster } from "@/components/ui/Toaster";
import { ClerkSessionBridge } from "@/lib/ClerkSessionBridge";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      refetchOnWindowFocus: false,
    },
  },
});

const container = document.getElementById("root") as HTMLElement;
if (container) {
  const routes = (
    <BrowserRouter>
      <AppRouter />
      <Toaster />
    </BrowserRouter>
  );
  const publishableKey = import.meta.env.VITE_CLERK_PUBLISHABLE_KEY?.trim();
  createRoot(container).render(
    <QueryClientProvider client={queryClient}>
      {publishableKey ? (
        <ClerkProvider publishableKey={publishableKey}>
          <ClerkSessionBridge>{routes}</ClerkSessionBridge>
        </ClerkProvider>
      ) : (
        routes
      )}
    </QueryClientProvider>,
  );
}