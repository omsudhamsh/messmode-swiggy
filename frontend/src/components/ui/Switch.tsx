import { cn } from "@/lib/cn";

export function Switch({
  checked,
  onChange,
  label,
  disabled = false,
}: {
  checked: boolean;
  onChange: (next: boolean) => void;
  label: string;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className="relative inline-flex h-11 w-14 shrink-0 items-center justify-center rounded-full disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange focus-visible:ring-offset-2 focus-visible:ring-offset-cream"
    >
      <span
        className={cn(
          "flex h-7 w-12 items-center rounded-full p-0.5 transition-colors duration-200",
          checked ? "bg-orange" : "bg-sand/80",
        )}
      >
        <span
          className={cn(
            "block size-6 rounded-full bg-surface shadow-[0_2px_6px_rgba(23,18,14,0.25)] transition-transform duration-200",
            checked ? "translate-x-5" : "translate-x-0",
          )}
        />
      </span>
    </button>
  );
}
