import { Check, Plus } from "lucide-react";
import type { ComponentProps, ReactNode } from "react";

import { cn } from "@/lib/cn";

export type ChipTone = "default" | "orange" | "forest" | "gold" | "ink";

const tones: Record<ChipTone, string> = {
  default: "border-line bg-surface text-ink-2",
  orange: "border-orange/25 bg-orange-soft text-orange-deep",
  forest: "border-forest/20 bg-forest-soft text-forest",
  gold: "border-gold/45 bg-gold-soft text-ink",
  ink: "border-ink bg-ink text-cream",
};

export interface ChipProps extends Omit<ComponentProps<"button">, "onClick"> {
  active?: boolean;
  onClick?: () => void;
  tone?: ChipTone;
  showIcon?: boolean;
}

export function Chip({
  active = false,
  onClick,
  tone = "default",
  showIcon = false,
  className,
  children,
  ...rest
}: ChipProps) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={cn(
        "inline-flex min-h-11 select-none items-center gap-1.5 rounded-full border px-3.5 py-2 text-left text-sm font-medium leading-tight transition-[background-color,border-color,color,transform] duration-150 active:scale-[0.97]",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange focus-visible:ring-offset-2 focus-visible:ring-offset-cream",
        active
          ? "border-orange bg-orange text-cream shadow-[0_6px_16px_rgba(238,90,18,0.22)]"
          : cn(tones[tone], "hover:border-ink/25"),
        className,
      )}
      {...rest}
    >
      {showIcon ? (
        active ? (
          <Check className="size-3.5 shrink-0" aria-hidden="true" strokeWidth={3} />
        ) : (
          <Plus className="size-3.5 shrink-0 opacity-55" aria-hidden="true" strokeWidth={2.5} />
        )
      ) : null}
      <span>{children}</span>
    </button>
  );
}

export function Tag({
  tone = "default",
  className,
  children,
}: {
  tone?: ChipTone;
  className?: string;
  children: ReactNode;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium leading-none",
        tones[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}
