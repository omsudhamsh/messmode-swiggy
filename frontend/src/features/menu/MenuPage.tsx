import { CalendarDays, CheckCircle2, Info } from "lucide-react";
import { Link } from "react-router-dom";

import { errorMessage, isApiError, type MenuItem } from "@/api/client";
import { useHostels, useMenu, useSession } from "@/api/queries";
import { EmptyState, ErrorState } from "@/components/feedback/States";
import { AppShell } from "@/components/layout/AppShell";
import { PageHeader } from "@/components/layout/Screen";
import { Skeleton } from "@/components/ui/Skeleton";

function MealList({ title, items }: { title: string; items: MenuItem[] }) {
  return (
    <section className="rounded-card border border-line bg-surface p-4" aria-label={title}>
      <h3 className="micro text-muted">{title}</h3>
      {items.length ? (
        <ul className="mt-2.5 space-y-2">
          {items.map((item) => (
            <li key={item.id} className="flex items-start gap-2 text-sm text-ink">
              <span className="mt-2 size-1.5 shrink-0 rounded-full bg-orange" aria-hidden="true" />
              <span className="min-w-0 flex-1">{item.dish_name ?? item.raw_text}</span>
              {item.disliked ? (
                <span className="shrink-0 rounded-full bg-orange-soft px-2 py-0.5 text-[10px] font-semibold text-orange-deep">
                  On your skip list
                </span>
              ) : null}
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-2 text-xs text-muted">No dishes listed.</p>
      )}
    </section>
  );
}

export default function MenuPage() {
  const session = useSession();
  const user = session.data?.user;
  const noHostel = Boolean(user && !user.hostel_id);
  const hostels = useHostels(session.isSuccess && noHostel);
  const menu = useMenu(undefined, session.isSuccess && Boolean(user?.hostel_id));

  return (
    <AppShell>
      <div className="px-5 pt-5 pb-6">
        <PageHeader
          eyebrow={user?.college_name ?? "Campus menu"}
          title="This week's menu"
          subtitle={user?.hostel_name ? `${user.hostel_name} · dishes on your skip list are marked.` : undefined}
        />

        {session.isPending ? (
          <div className="space-y-3" aria-busy="true">
            <Skeleton className="h-20 w-full" />
            <Skeleton className="h-32 w-full" />
            <Skeleton className="h-32 w-full" />
          </div>
        ) : session.isError ? (
          <ErrorState title="Couldn't load your account" message={errorMessage(session.error)} />
        ) : !user?.hostel_id ? (
          hostels.isPending ? (
            <div className="space-y-3" aria-busy="true">
              <Skeleton className="h-20 w-full" />
            </div>
          ) : hostels.isError ? (
            <ErrorState
              title="Couldn't load hostels"
              message={errorMessage(hostels.error)}
              onRetry={() => void hostels.refetch()}
            />
          ) : (hostels.data?.length ?? 0) === 0 ? (
            <EmptyState
              icon={<Info className="size-6" aria-hidden="true" />}
              title="No mess is linked yet"
              body="Your college doesn't have a mess on Mess Mode yet. Your profile and skip list are saved; check back after the campus team publishes a menu."
              action={
                <Link
                  to="/profile"
                  className="inline-flex min-h-11 items-center rounded-control bg-orange px-4 font-semibold text-cream focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange"
                >
                  Open profile
                </Link>
              }
            />
          ) : (
            <EmptyState
              icon={<Info className="size-6" aria-hidden="true" />}
              title="Pick your hostel first"
              body="Choose your hostel to see this week's mess menu and closing time."
              action={
                <Link
                  to="/onboarding/hostel"
                  className="inline-flex min-h-11 items-center rounded-control bg-orange px-4 font-semibold text-cream focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange"
                >
                  Choose hostel
                </Link>
              }
            />
          )
        ) : menu.isPending ? (
          <div className="space-y-3" aria-busy="true">
            <Skeleton className="h-24 w-full" />
            <Skeleton className="h-32 w-full" />
            <Skeleton className="h-32 w-full" />
          </div>
        ) : menu.isError && isApiError(menu.error) && menu.error.status === 404 ? (
          <EmptyState
            icon={<CalendarDays className="size-6" aria-hidden="true" />}
            title="No published menu yet"
            body="Your campus mess team hasn't published a menu for this week."
          />
        ) : menu.isError ? (
          <ErrorState
            title="Couldn't load the menu"
            message={errorMessage(menu.error)}
            onRetry={() => void menu.refetch()}
          />
        ) : menu.data ? (
          <div className="space-y-3">
            <p className="flex items-center gap-2 rounded-control bg-forest-soft px-3.5 py-2.5 text-xs font-medium text-forest">
              <CheckCircle2 className="size-4 shrink-0" aria-hidden="true" />
              Week of {new Date(`${menu.data.week_start}T12:00:00`).toLocaleDateString("en-IN", {
                day: "numeric",
                month: "long",
                year: "numeric",
              })}
            </p>
            {menu.data.days.map((day) => (
              <article key={day.date} className="space-y-2.5 rounded-card border border-line bg-surface/70 p-3.5">
                <h2 className="font-display text-base font-bold text-ink">
                  {day.weekday} ·{" "}
                  {new Date(`${day.date}T12:00:00`).toLocaleDateString("en-IN", {
                    day: "numeric",
                    month: "short",
                  })}
                </h2>
                <div className="grid gap-2.5">
                  <MealList title="Lunch" items={day.lunch} />
                  <MealList title="Dinner" items={day.dinner} />
                </div>
              </article>
            ))}
          </div>
        ) : null}
      </div>
    </AppShell>
  );
}
