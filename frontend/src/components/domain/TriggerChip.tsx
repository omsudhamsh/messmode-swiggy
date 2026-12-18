import { Repeat2, ThumbsDown } from "lucide-react";

import { cn } from "@/lib/cn";

export function TriggerChip({
  type,
  name,
  className,
}: {
  type: string;
  name: string;
  className?: string;
}) {
  const repeat = type === "repeat";
  return (
    <span
      className={cn(
        "inline-flex min-h-9 max-w-full items-center gap-1.5 rounded-full border px-3 py-1.5 text-[12.5px] font-medium leading-tight",
        repeat ? "border-gold/50 bg-gold-soft text-ink" : "border-orange/20 bg-orange-soft text-orange-deep",
        className,
      )}
    >
      {repeat ? (
        <Repeat2 className="size-3.5 shrink-0" aria-hidden="true" />
      ) : (
        <ThumbsDown className="size-3.5 shrink-0" aria-hidden="true" />
      )}
      <span className="truncate">{name}</span>
    </span>
  );
}

export function TriggerMetaChip({ type, className }: { type: string; className?: string }) {
  if (type !== "repeat") return null;
  return (
    <span
      className={cn(
        "micro inline-flex min-h-9 items-center gap-1.5 rounded-full border border-gold/50 bg-gold-soft px-3 py-1.5 text-[10px] text-ink",
        className,
      )}
    >
      <Repeat2 className="size-3" aria-hidden="true" />
      2nd time this week
    </span>
  );
}
