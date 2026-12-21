import { ArrowRight, CheckCircle2, Link2, Link2Off, RefreshCw, Unlink } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { errorMessage } from "@/api/client";
import { useSwiggyStart, useSwiggyStatus, useUnlinkSwiggy } from "@/api/queries";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { cn } from "@/lib/cn";
import { toast } from "@/lib/toast";

function expiryLabel(value?: string | null): string | null {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return new Intl.DateTimeFormat("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(date);
}

export function SwiggyCard() {
  const navigate = useNavigate();
  const status = useSwiggyStatus();
  const start = useSwiggyStart();
  const unlink = useUnlinkSwiggy();
  const [error, setError] = useState<string | null>(null);

  const linked = Boolean(status.data?.linked);
  const expired = status.data?.status === "expired";
  const expires = expiryLabel(status.data?.expires_at);

  async function connect() {
    setError(null);
    try {
      const { authorize_url } = await start.mutateAsync("/profile");
      window.location.assign(authorize_url);
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function disconnect() {
    setError(null);
    try {
      await unlink.mutateAsync();
      toast("Swiggy disconnected. Your demo menu still works.", "success");
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <section
      className="mt-4 rounded-card border border-line bg-surface p-4"
      aria-labelledby="swiggy-connection"
    >
      <div className="flex items-start gap-3">
        <span
          className={cn(
            "flex size-10 shrink-0 items-center justify-center rounded-2xl",
            linked ? "bg-forest-soft text-forest" : "bg-orange-soft text-orange-deep",
          )}
        >
          {linked ? (
            <CheckCircle2 className="size-[18px]" aria-hidden="true" />
          ) : (
            <Link2 className="size-[18px]" aria-hidden="true" />
          )}
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 id="swiggy-connection" className="font-display text-lg font-bold text-ink">
              Swiggy account
            </h2>
            <span
              className={cn(
                "rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em]",
                linked
                  ? "bg-forest-soft text-forest"
                  : expired
                    ? "bg-danger-soft text-danger"
                    : "bg-cream text-muted",
              )}
            >
              {linked ? "Connected" : expired ? "Expired" : "Not connected"}
            </span>
          </div>
          <p className="mt-1 text-xs leading-relaxed text-muted">
            {linked
              ? "Swiggy is linked to this account. Live menus and COD checkout use it when the Swiggy provider is enabled."
              : "Connect Swiggy to use live menus and COD checkout. Your demo menu works without it."}
          </p>
        </div>
      </div>

      {status.isPending ? (
        <div className="mt-3 space-y-2" aria-busy="true">
          <Skeleton className="h-4 w-2/3" />
          <Skeleton className="h-10 w-full" />
        </div>
      ) : status.isError ? (
        <div className="mt-3 flex items-center justify-between gap-3 rounded-control bg-danger-soft/50 px-3 py-2">
          <p role="alert" className="text-xs font-medium text-danger">
            {errorMessage(status.error)}
          </p>
          <Button size="sm" variant="secondary" onClick={() => void status.refetch()}>
            <RefreshCw className="size-3.5" aria-hidden="true" />
            Retry
          </Button>
        </div>
      ) : (
        <>
          {linked ? (
            <>
              <p className="mt-3 flex items-center gap-1.5 text-[11px] text-muted">
                <Link2Off className="size-3.5" aria-hidden="true" />
                {expires ? `Access valid until ${expires}. Tokens refresh automatically.` : "Tokens refresh automatically."}
              </p>
              <Button className="mt-3" size="lg" fullWidth onClick={() => navigate("/")}>
                Go to tonight&apos;s picks
                <ArrowRight className="size-4" aria-hidden="true" />
              </Button>
              <Button
                className="mt-2"
                variant="secondary"
                size="lg"
                fullWidth
                loading={unlink.isPending}
                onClick={() => void disconnect()}
              >
                <Unlink className="size-4" aria-hidden="true" />
                Disconnect Swiggy
              </Button>
            </>
          ) : (
            <Button
              className="mt-3"
              size="lg"
              fullWidth
              loading={start.isPending}
              onClick={() => void connect()}
            >
              <Link2 className="size-4" aria-hidden="true" />
              {expired ? "Reconnect Swiggy" : "Connect Swiggy"}
            </Button>
          )}
        </>
      )}

      {error ? (
        <p role="alert" className="mt-2 rounded-control bg-danger-soft px-3 py-2 text-xs font-medium text-danger">
          {error}
        </p>
      ) : null}
    </section>
  );
}
