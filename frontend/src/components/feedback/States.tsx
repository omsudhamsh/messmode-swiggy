import { motion, useReducedMotion } from "motion/react";
import { AlertCircle, RefreshCw, WifiOff } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/cn";
import { useOnline } from "@/lib/offline";
import { Button } from "../ui/Button";

export function EmptyState({
  icon,
  title,
  body,
  action,
  className,
}: {
  icon?: ReactNode;
  title: string;
  body?: string;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center rounded-card border border-dashed border-line bg-surface/60 px-6 py-8 text-center",
        className,
      )}
    >
      {icon ? (
        <div className="mb-3 flex size-12 items-center justify-center rounded-2xl bg-orange-soft text-orange">
          {icon}
        </div>
      ) : null}
      <h3 className="font-display text-lg font-bold tracking-[-0.015em] text-ink">{title}</h3>
      {body ? <p className="mt-1.5 max-w-[34ch] text-sm leading-relaxed text-ink-2">{body}</p> : null}
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

export function ErrorState({
  title = "Couldn't load this",
  message,
  onRetry,
  action,
  className,
}: {
  title?: string;
  message?: string;
  onRetry?: () => void;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col items-center rounded-card border border-danger/15 bg-danger-soft/50 px-6 py-8 text-center",
        className,
      )}
    >
      <div className="mb-3 flex size-12 items-center justify-center rounded-2xl bg-danger-soft text-danger">
        <AlertCircle className="size-6" aria-hidden="true" />
      </div>
      <h3 className="font-display text-lg font-bold tracking-[-0.015em] text-ink">{title}</h3>
      {message ? <p className="mt-1.5 max-w-[36ch] text-sm leading-relaxed text-ink-2">{message}</p> : null}
      <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
        {onRetry ? (
          <Button variant="secondary" onClick={onRetry}>
            <RefreshCw className="size-4" aria-hidden="true" />
            Try again
          </Button>
        ) : null}
        {action}
      </div>
    </div>
  );
}

export function OfflineBanner() {
  const online = useOnline();
  if (online) return null;
  return (
    <div
      role="status"
      className="sticky top-0 z-40 flex items-center justify-center gap-2 bg-ink px-4 py-2 text-xs font-medium text-cream"
    >
      <WifiOff className="size-3.5" aria-hidden="true" />
      You're offline — showing your last saved picks.
    </div>
  );
}

export function SuccessCheck({ className, size = 72 }: { className?: string; size?: number }) {
  const reduceMotion = useReducedMotion();
  return (
    <div
      className={cn(
        "flex items-center justify-center rounded-full bg-forest-soft text-forest",
        className,
      )}
      style={{ width: size, height: size }}
      aria-hidden="true"
    >
      <svg viewBox="0 0 52 52" fill="none" width={size * 0.55} height={size * 0.55}>
        <motion.circle
          cx="26"
          cy="26"
          r="22"
          stroke="currentColor"
          strokeWidth="3"
          strokeOpacity="0.25"
          initial={reduceMotion ? { opacity: 0 } : { pathLength: 0 }}
          animate={reduceMotion ? { opacity: 1 } : { pathLength: 1 }}
          transition={{ duration: 0.32, ease: "easeOut" }}
        />
        <motion.path
          d="M15.5 27.2 22.6 34 36.8 19"
          stroke="currentColor"
          strokeWidth="3.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          initial={reduceMotion ? { opacity: 0 } : { pathLength: 0 }}
          animate={reduceMotion ? { opacity: 1 } : { pathLength: 1 }}
          transition={{ duration: 0.4, ease: "easeOut", delay: reduceMotion ? 0 : 0.12 }}
        />
      </svg>
    </div>
  );
}
