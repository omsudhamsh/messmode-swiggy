import { ArrowLeft } from "lucide-react";
import { Link } from "react-router-dom";

import { cn } from "@/lib/cn";
import { BowlMark } from "./AppShell";

/** Sticky top bar for rep / admin / dev consoles. */
export function ConsoleTopBar({
  label,
  backTo = "/profile",
  backLabel = "Back to app",
  className,
}: {
  label: string;
  backTo?: string;
  backLabel?: string;
  className?: string;
}) {
  return (
    <header
      className={cn(
        "sticky top-0 z-30 border-b border-line/80 bg-cream/85 backdrop-blur-xl",
        className,
      )}
    >
      <div className="mx-auto flex w-full max-w-3xl items-center justify-between gap-3 px-5 py-3 md:px-8">
        <Link
          to="/"
          className="inline-flex min-h-11 items-center gap-2 rounded-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange"
          aria-label="Mess Mode home"
        >
          <BowlMark className="size-7" />
          <span className="font-display text-[16px] font-extrabold tracking-[-0.03em] text-ink">Mess Mode</span>
          <span className="micro ml-1 hidden rounded-full border border-line bg-surface px-2 py-1 text-muted sm:inline">
            {label}
          </span>
        </Link>
        <Link
          to={backTo}
          className="inline-flex min-h-11 items-center gap-1.5 rounded-full px-3 text-sm font-semibold text-ink-2 transition-colors hover:bg-ink/[0.06] hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          {backLabel}
        </Link>
      </div>
    </header>
  );
}
