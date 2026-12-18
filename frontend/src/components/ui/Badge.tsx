import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

type BadgeTone = "neutral" | "orange" | "forest" | "gold" | "danger" | "ink";

const tones: Record<BadgeTone, string> = {
  neutral: "bg-ink/[0.06] text-ink-2",
  orange: "bg-orange-soft text-orange-deep",
  forest: "bg-forest-soft text-forest",
  gold: "bg-gold-soft text-ink",
  danger: "bg-danger-soft text-danger",
  ink: "bg-ink text-cream",
};

export function Badge({
  tone = "neutral",
  className,
  children,
}: {
  tone?: BadgeTone;
  className?: string;
  children: ReactNode;
}) {
  return (
    <span
      className={cn(
        "micro inline-flex items-center gap-1 rounded-full px-2 py-1 text-[10px] leading-none",
        tones[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}
