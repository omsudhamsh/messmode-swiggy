import { CalendarDays, ReceiptText, UserRound, UtensilsCrossed } from "lucide-react";
import type { ReactNode } from "react";
import { NavLink, Outlet } from "react-router-dom";

import { cn } from "@/lib/cn";
import { OfflineBanner } from "@/components/feedback/States";

export function BowlMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" className={cn("size-8", className)} aria-hidden="true">
      <rect width="64" height="64" rx="17" fill="#EE5A12" />
      <path d="M14 36h36a18 18 0 0 1-36 0Z" fill="#FAF4EA" />
      <rect x="12" y="33.5" width="40" height="4.5" rx="2.2" fill="#FAF4EA" />
      <rect x="27" y="41" width="10" height="3" rx="1.5" fill="#FAF4EA" />
      <rect x="20" y="21" width="3.6" height="10" rx="1.8" fill="#E9B949" />
      <rect x="30.2" y="16" width="3.6" height="15" rx="1.8" fill="#E9B949" />
      <rect x="40.4" y="21" width="3.6" height="10" rx="1.8" fill="#E9B949" />
    </svg>
  );
}

export function Wordmark({
  className,
  compact = false,
}: {
  className?: string;
  compact?: boolean;
}) {
  return (
    <span className={cn("inline-flex items-center gap-2", className)}>
      <BowlMark className={compact ? "size-7" : "size-8"} />
      <span className={cn("font-display font-extrabold tracking-[-0.035em] text-ink", compact ? "text-[17px]" : "text-[19px]")}>
        Mess Mode
      </span>
    </span>
  );
}

const NAV_ITEMS = [
  { to: "/", label: "Tonight", icon: UtensilsCrossed, end: true },
  { to: "/menu", label: "Menu", icon: CalendarDays, end: false },
  { to: "/activity", label: "Activity", icon: ReceiptText, end: false },
  { to: "/profile", label: "Profile", icon: UserRound, end: false },
];

export function BottomNav() {
  return (
    <nav
      aria-label="Primary"
      className="pointer-events-none fixed inset-x-0 bottom-0 z-40 flex justify-center pb-[env(safe-area-inset-bottom)]"
    >
      <div className="pointer-events-auto w-full max-w-[480px] border-t border-line bg-surface/90 px-3 pt-2 pb-2 shadow-[0_-12px_30px_rgba(23,18,14,0.06)] backdrop-blur-xl">
        <ul className="grid grid-cols-4 gap-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <li key={to}>
              <NavLink
                to={to}
                end={end}
                className={({ isActive }) =>
                  cn(
                    "flex min-h-14 flex-col items-center justify-center gap-1 rounded-2xl px-2 py-1.5 text-[11px] font-medium transition-colors duration-150",
                    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange",
                    isActive ? "text-orange" : "text-ink-2 hover:text-ink",
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    <span
                      className={cn(
                        "flex h-7 w-12 items-center justify-center rounded-full transition-colors duration-200",
                        isActive ? "bg-orange-soft" : "bg-transparent",
                      )}
                    >
                      <Icon className="size-[19px]" strokeWidth={isActive ? 2.4 : 2} aria-hidden="true" />
                    </span>
                    <span>{label}</span>
                  </>
                )}
              </NavLink>
            </li>
          ))}
        </ul>
      </div>
    </nav>
  );
}

export function AppShell({ children, hideNav = false }: { children?: ReactNode; hideNav?: boolean }) {
  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-[480px] flex-col">
      <OfflineBanner />
      <main className={cn("flex-1", !hideNav && "pb-28")}>{children ?? <Outlet />}</main>
      {hideNav ? null : <BottomNav />}
    </div>
  );
}

export function ConsoleShell({ children }: { children?: ReactNode }) {
  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-3xl flex-col">
      <OfflineBanner />
      <main className="flex-1 pb-12">{children ?? <Outlet />}</main>
    </div>
  );
}
