import { Clock3 } from "lucide-react";
import { useEffect, useState } from "react";

import { cn } from "@/lib/cn";
import { formatHhmm } from "@/lib/time";

/**
 * Ticking "closes in" pill. It counts down from the payload's `minutes_to_close` rather than
 * the wall clock, so the simulated demo evening and a live evening behave the same.
 */
export function CountdownPill({
  closeAt,
  minutesToClose,
  status,
}: {
  closeAt: string;
  minutesToClose: number;
  status: "upcoming" | "closing" | "closed";
}) {
  const [elapsedSec, setElapsedSec] = useState(0);

  useEffect(() => {
    setElapsedSec(0);
    if (status === "closed" || minutesToClose <= 0) return;
    const started = Date.now();
    const timer = window.setInterval(() => {
      setElapsedSec(Math.floor((Date.now() - started) / 1000));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [minutesToClose, status]);

  const remainingSec = Math.max(0, minutesToClose * 60 - elapsedSec);
  const totalMinutes = Math.floor(remainingSec / 60);
  const seconds = remainingSec % 60;
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  const closed = status === "closed" || remainingSec <= 0;

  const label = closed
    ? "Mess closed"
    : hours > 0
      ? `Closes in ${hours}h ${minutes}m`
      : totalMinutes >= 10
        ? `Closes in ${totalMinutes}m`
        : `Closes in ${minutes}m ${String(seconds).padStart(2, "0")}s`;

  const tone = closed
    ? "bg-ink/[0.06] text-ink-2"
    : totalMinutes <= 45
      ? "bg-orange-soft text-orange-deep"
      : "bg-forest-soft text-forest";

  return (
    <span
      className={cn(
        "inline-flex min-h-9 items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold",
        tone,
      )}
      title={`Mess closes at ${formatHhmm(closeAt)}`}
      aria-label={`Mess closes at ${formatHhmm(closeAt)}. ${label}.`}
    >
      <Clock3 className="size-3.5 shrink-0" aria-hidden="true" />
      <span className="tabular">{label}</span>
      <span className="text-[10px] font-medium opacity-65">· {formatHhmm(closeAt)}</span>
    </span>
  );
}
