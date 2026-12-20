import { useEffect, useMemo, useState, type ChangeEvent } from "react";
import { AlertCircle, CalendarDays, CheckCircle2, ImagePlus, Upload } from "lucide-react";
import { Link } from "react-router-dom";

import { errorMessage } from "@/api/client";
import type { RepDraftItem } from "@/api/client";
import { usePublishRepMenu, useRepMenu, useRepMenus, useSaveRepDraft, useSession, useUploadRepMenu } from "@/api/queries";
import { ErrorState, EmptyState } from "@/components/feedback/States";
import { ConsoleTopBar } from "@/components/layout/ConsoleTopBar";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { useToken } from "@/lib/auth-store";
import { addDays, formatDateLabel, formatWeekRange, mondayOf, todayIst, weekdayLong } from "@/lib/time";

const MEALS = [
  { slot: "lunch", label: "Lunch" },
  { slot: "dinner", label: "Dinner" },
] as const;

function draftKey(serviceDate: string, slot: string): string {
  return `${serviceDate}:${slot}`;
}

function toDraftText(items: NonNullable<ReturnType<typeof useRepMenu>["data"]>["items"]): Record<string, string> {
  const grouped: Record<string, string[]> = {};
  for (const item of items ?? []) {
    const key = draftKey(item.service_date, item.meal_slot);
    grouped[key] ??= [];
    grouped[key].push(item.raw_text);
  }
  return Object.fromEntries(Object.entries(grouped).map(([key, lines]) => [key, lines.join("\n")]));
}

export default function RepMenusPage() {
  const token = useToken();
  const session = useSession();
  const canManage = session.data?.user.role === "rep" || session.data?.user.role === "admin";
  const menus = useRepMenus(session.isSuccess && Boolean(canManage));
  const [activeId, setActiveId] = useState<string | undefined>();
  const menu = useRepMenu(activeId);
  const menuData = menu.data;
  const upload = useUploadRepMenu();
  const saveDraft = useSaveRepDraft(activeId ?? "");
  const publish = usePublishRepMenu(activeId ?? "");

  const [weekStart, setWeekStart] = useState(() => addDays(mondayOf(todayIst()), 7));
  const [photos, setPhotos] = useState<File[]>([]);
  const [draftText, setDraftText] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (menuData) setDraftText(toDraftText(menuData.items));
  }, [menuData]);

  const weekDays = useMemo(
    () => Array.from({ length: 7 }, (_, index) => addDays(menu.data?.week_start ?? weekStart, index)),
    [menu.data?.week_start, weekStart],
  );

  function collectItems(): RepDraftItem[] {
    return weekDays.flatMap((serviceDate) =>
      MEALS.flatMap(({ slot }) =>
        (draftText[draftKey(serviceDate, slot)] ?? "")
          .split(/\r?\n/)
          .map((rawText) => rawText.trim())
          .filter(Boolean)
          .map((raw_text) => ({ service_date: serviceDate, meal_slot: slot, raw_text })),
      ),
    );
  }

  async function createDraft(event: ChangeEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setNotice(null);
    if (photos.length < 1 || photos.length > 7) {
      setError("Choose between one and seven menu photos.");
      return;
    }
    const form = new FormData();
    form.append("week_start", weekStart);
    photos.forEach((photo) => form.append("photos", photo));
    try {
      const created = await upload.mutateAsync({ form });
      setActiveId(created.id);
      setPhotos([]);
      setNotice("Menu photos received. Review every line and add any missing items before publishing.");
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function save(publishAfterSave = false) {
    if (!activeId || !menu.data || menu.data.status === "published") return;
    setError(null);
    setNotice(null);
    const items = collectItems();
    if (publishAfterSave) {
      const missingDinner = weekDays.filter(
        (serviceDate) => !items.some((item) => item.service_date === serviceDate && item.meal_slot === "dinner"),
      );
      if (missingDinner.length) {
        setError(`Add at least one dinner dish for ${missingDinner.map(weekdayLong).join(", ")} before publishing.`);
        return;
      }
    }
    try {
      await saveDraft.mutateAsync(items);
      if (publishAfterSave) {
        await publish.mutateAsync();
        setNotice("This week's confirmed menu is now published for students.");
      } else {
        setNotice("Menu draft saved.");
      }
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  if (!token) {
    return (
      <div className="mx-auto flex min-h-dvh max-w-3xl flex-col px-5">
        <ConsoleTopBar label="Mess rep" backTo="/auth" backLabel="Sign in" />
        <main className="flex flex-1 items-center py-8">
          <EmptyState
            title="Sign in as a CMR mess rep"
            body="The weekly menu is managed by an assigned mess rep. Sign in to continue."
            action={<Link className="text-sm font-semibold text-orange-deep underline" to="/auth">Go to sign in</Link>}
          />
        </main>
      </div>
    );
  }

  if (session.isPending) {
    return <div className="p-8 text-center text-sm text-muted" role="status">Loading your rep workspace…</div>;
  }
  if (session.isError) {
    return (
      <main className="mx-auto max-w-3xl px-5 py-8">
        <ErrorState title="Couldn't load your account" message={errorMessage(session.error)} />
      </main>
    );
  }
  if (!canManage) {
    return (
      <div className="mx-auto flex min-h-dvh max-w-3xl flex-col px-5">
        <ConsoleTopBar label="Mess rep" />
        <main className="flex flex-1 items-center py-8">
          <EmptyState
            icon={<AlertCircle className="size-6" aria-hidden="true" />}
            title="Rep access required"
            body="Ask the CMR pilot admin to assign your account to a hostel as a mess rep."
            action={<Link className="text-sm font-semibold text-orange-deep underline" to="/">Return to Tonight</Link>}
          />
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-dvh bg-cream">
      <ConsoleTopBar label={`${session.data?.user.college_name ?? "Your campus"} · Mess rep`} backTo="/tonight" />
      <main className="mx-auto w-full max-w-3xl space-y-5 px-5 py-6 md:px-8 md:py-8">
        <header>
          <p className="micro text-orange">{session.data?.user.college_name ?? "Your campus"}</p>
          <h1 className="mt-1 font-display text-[28px] font-extrabold tracking-[-0.035em] text-ink">
            Weekly mess menu
          </h1>
          <p className="mt-2 max-w-[60ch] text-sm leading-relaxed text-ink-2">
            Upload the mess board for your assigned hostel, check the extracted dishes, then publish the confirmed week.
          </p>
        </header>

        {session.data?.user.college_name === "CMR ENGINEERING COLLEGE" &&
        session.data.user.hostel_name === "Block A" ? (
          <div className="rounded-card border border-gold/50 bg-gold-soft px-4 py-3 text-[13px] leading-relaxed text-ink-2">
            The current Block A menu is seeded demo data, not a confirmed campus menu. Verify hostel details and meal
            times with the campus mess team; meal recommendations are mock options until an approved food provider is connected.
          </div>
        ) : null}

        <Card className="p-4 sm:p-5">
          <div className="flex items-start gap-3">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-2xl bg-orange-soft text-orange-deep">
              <ImagePlus className="size-5" aria-hidden="true" />
            </span>
            <div>
              <h2 className="font-display text-lg font-bold text-ink">Start a menu draft</h2>
              <p className="mt-1 text-[13px] leading-relaxed text-ink-2">
                Use a clear photo of the actual weekly board. If menu extraction is unavailable, you can enter every
                dish manually after the upload.
              </p>
            </div>
          </div>
          <form onSubmit={(event) => void createDraft(event)} className="mt-4 space-y-4">
            <Input
              label="Week containing"
              type="date"
              value={weekStart}
              onChange={(event) => setWeekStart(event.target.value)}
              hint="The selected date is matched to its Monday-to-Sunday week."
            />
            <label className="flex min-h-14 cursor-pointer items-center gap-3 rounded-control border border-line bg-cream/60 px-4 py-3 text-sm text-ink hover:border-orange/40">
              <Upload className="size-4 shrink-0 text-orange-deep" aria-hidden="true" />
              <span className="min-w-0 flex-1">
                <span className="block font-semibold">Choose menu photos</span>
                <span className="mt-0.5 block text-xs text-muted">
                  JPEG, PNG, WebP or HEIC · up to 7 photos, 8 MB each
                </span>
              </span>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp,image/heic"
                capture="environment"
                multiple
                className="sr-only"
                onChange={(event) => setPhotos(Array.from(event.target.files ?? []))}
              />
            </label>
            {photos.length ? (
              <p className="text-xs text-muted" role="status">{photos.length} photo{photos.length === 1 ? "" : "s"} selected</p>
            ) : null}
            {error ? <p role="alert" className="text-sm font-medium text-danger">{error}</p> : null}
            <Button type="submit" fullWidth loading={upload.isPending}>
              <Upload className="size-4" aria-hidden="true" />
              Create draft from photos
            </Button>
          </form>
        </Card>

        <section aria-labelledby="menus-heading">
          <div className="mb-3 flex items-center justify-between gap-3">
            <h2 id="menus-heading" className="font-display text-lg font-bold text-ink">Recent weeks</h2>
            {menus.data ? <span className="text-xs text-muted">{menus.data.length} saved</span> : null}
          </div>
          {menus.isPending ? (
            <p className="py-4 text-sm text-muted" role="status">Loading saved menus…</p>
          ) : menus.isError ? (
            <ErrorState title="Couldn't load menus" message={errorMessage(menus.error)} onRetry={() => void menus.refetch()} />
          ) : menus.data.length === 0 ? (
            <EmptyState
              icon={<CalendarDays className="size-6" aria-hidden="true" />}
              title="No menu drafts yet"
              body="Upload the weekly board to create the first draft for your hostel."
            />
          ) : (
            <ul className="space-y-2">
              {menus.data.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    onClick={() => {
                      setError(null);
                      setNotice(null);
                      setActiveId(item.id);
                    }}
                    className={`flex min-h-16 w-full items-center gap-3 rounded-card border px-4 py-3 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange ${
                      activeId === item.id ? "border-orange bg-surface shadow-soft" : "border-line bg-surface hover:border-ink/25"
                    }`}
                  >
                    <CalendarDays className="size-4 shrink-0 text-orange-deep" aria-hidden="true" />
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-semibold text-ink">{formatWeekRange(item.week_start)}</span>
                      <span className="mt-0.5 block text-xs text-muted">
                        {item.item_count} dishes · {item.photo_count} photos
                        {item.ocr_note === "seeded" ? " · demo seed" : ""}
                      </span>
                    </span>
                    <span className="rounded-full bg-cream px-2.5 py-1 text-[11px] font-semibold capitalize text-ink-2">
                      {item.status}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        {activeId ? (
          <section aria-labelledby="review-heading" className="space-y-3">
            {menu.isPending ? (
              <p className="py-5 text-center text-sm text-muted" role="status">Loading menu draft…</p>
            ) : menu.isError ? (
              <ErrorState title="Couldn't open this menu" message={errorMessage(menu.error)} onRetry={() => void menu.refetch()} />
            ) : menu.data ? (
              <>
                <div className="flex flex-wrap items-end justify-between gap-2">
                  <div>
                    <p className="micro text-orange">{menu.data.status === "published" ? "Published menu" : "Review before publish"}</p>
                    <h2 id="review-heading" className="mt-1 font-display text-xl font-bold text-ink">
                      {formatWeekRange(menu.data.week_start)}
                    </h2>
                  </div>
                  <span className="text-xs text-muted">{menu.data.items?.length ?? 0} menu lines</span>
                </div>
                {menu.data.ocr_note === "unavailable" ? (
                  <div className="rounded-control border border-line bg-surface px-4 py-3 text-[13px] leading-relaxed text-ink-2">
                    Menu text extraction is not configured. Enter the board's dishes below; each line becomes one menu item.
                  </div>
                ) : null}
                {menu.data.status === "published" ? (
                  <div className="flex items-start gap-2 rounded-control border border-forest/20 bg-forest-soft px-4 py-3 text-[13px] leading-relaxed text-forest">
                    <CheckCircle2 className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
                    Published menus are locked. The seeded demo week can be replaced with a confirmed CMR menu photo for the same week.
                  </div>
                ) : null}

                {weekDays.map((serviceDate) => (
                  <Card key={serviceDate} className="p-4">
                    <h3 className="mb-3 text-sm font-bold text-ink">
                      {weekdayLong(serviceDate)} <span className="font-normal text-muted">· {formatDateLabel(serviceDate, { weekday: false })}</span>
                    </h3>
                    <div className="space-y-3">
                      {MEALS.map(({ slot, label }) => (
                        <div key={slot}>
                          <label htmlFor={draftKey(serviceDate, slot)} className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-muted">
                            {label}
                          </label>
                          <textarea
                            id={draftKey(serviceDate, slot)}
                            rows={3}
                            disabled={menu.data.status === "published"}
                            value={draftText[draftKey(serviceDate, slot)] ?? ""}
                            onChange={(event) =>
                              setDraftText((current) => ({ ...current, [draftKey(serviceDate, slot)]: event.target.value }))
                            }
                            aria-label={`${label} menu for ${weekdayLong(serviceDate)}`}
                            className="w-full resize-y rounded-control border border-line bg-cream/50 px-3.5 py-3 text-sm leading-relaxed text-ink outline-none focus:border-orange focus:ring-2 focus:ring-orange/20 disabled:opacity-70"
                          />
                          <p className="mt-1 text-[11px] text-muted">One dish per line</p>
                        </div>
                      ))}
                    </div>
                  </Card>
                ))}

                {error ? <p role="alert" className="rounded-control bg-danger-soft px-4 py-3 text-sm font-medium text-danger">{error}</p> : null}
                {notice ? <p role="status" className="rounded-control bg-forest-soft px-4 py-3 text-sm font-medium text-forest">{notice}</p> : null}
                {menu.data.status !== "published" ? (
                  <div className="grid gap-2 sm:grid-cols-2">
                    <Button
                      variant="secondary"
                      fullWidth
                      loading={saveDraft.isPending}
                      disabled={publish.isPending}
                      onClick={() => void save()}
                    >
                      Save draft
                    </Button>
                    <Button
                      fullWidth
                      loading={publish.isPending}
                      disabled={saveDraft.isPending}
                      onClick={() => void save(true)}
                    >
                      <CheckCircle2 className="size-4" aria-hidden="true" />
                      Save & publish menu
                    </Button>
                  </div>
                ) : null}
              </>
            ) : null}
          </section>
        ) : null}
      </main>
    </div>
  );
}
