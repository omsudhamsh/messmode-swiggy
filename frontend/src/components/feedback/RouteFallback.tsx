import { BowlMark } from "@/components/layout/AppShell";

export function RouteFallback() {
  return (
    <div className="flex min-h-dvh flex-col items-center justify-center gap-3" role="status" aria-live="polite">
      <BowlMark className="size-12 animate-pulse-soft" />
      <p className="micro text-muted">Setting the table…</p>
    </div>
  );
}
