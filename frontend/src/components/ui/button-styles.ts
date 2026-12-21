import { cn } from "@/lib/cn";

export type ButtonVariant = "primary" | "secondary" | "ghost" | "forest" | "danger" | "gold";
export type ButtonSize = "sm" | "md" | "lg" | "icon";

const variants: Record<ButtonVariant, string> = {
  primary:
    "bg-orange text-cream shadow-[0_10px_24px_rgba(238,90,18,0.28)] hover:bg-orange-deep disabled:shadow-none",
  secondary: "border border-line bg-surface text-ink hover:border-ink/25 hover:bg-cream/60",
  ghost: "text-ink-2 hover:bg-ink/[0.06] hover:text-ink",
  forest: "bg-forest text-cream hover:bg-[#184a3a]",
  danger: "bg-danger text-white hover:bg-[#96190f]",
  gold: "bg-gold text-ink hover:bg-[#dfab35]",
};

const sizes: Record<ButtonSize, string> = {
  sm: "min-h-11 px-3.5 text-sm",
  md: "min-h-12 px-4 text-[15px]",
  lg: "min-h-13 px-5 text-base",
  icon: "h-11 w-11",
};

/** Shared button/link styling so anchors and buttons stay pixel-identical. */
export function buttonClass({
  variant = "primary",
  size = "md",
  fullWidth = false,
  className,
}: {
  variant?: ButtonVariant;
  size?: ButtonSize;
  fullWidth?: boolean;
  className?: string;
} = {}): string {
  return cn(
    "inline-flex select-none items-center justify-center gap-2 rounded-control font-semibold tracking-[-0.01em] transition-[transform,background-color,border-color,color,opacity,box-shadow] duration-150 active:scale-[0.98] disabled:pointer-events-none disabled:opacity-50",
    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange focus-visible:ring-offset-2 focus-visible:ring-offset-cream",
    variants[variant],
    sizes[size],
    fullWidth && "w-full",
    className,
  );
}
