import { cn } from "@/lib/cn";

export function ProgressDots({
  total,
  current,
  className,
}: {
  total: number;
  /** Zero-based index of the active step. */
  current: number;
  className?: string;
}) {
  return (
    <div
      className={cn("flex items-center gap-1.5", className)}
      role="progressbar"
      aria-valuemin={1}
      aria-valuemax={total}
      aria-valuenow={Math.min(current + 1, total)}
      aria-label={`Step ${Math.min(current + 1, total)} of ${total}`}
    >
      {Array.from({ length: total }, (_, index) => (
        <span
          key={index}
          className={cn(
            "h-1.5 rounded-full transition-all duration-300",
            index < current ? "w-4 bg-orange/45" : index === current ? "w-8 bg-orange" : "w-4 bg-line",
          )}
        />
      ))}
    </div>
  );
}
