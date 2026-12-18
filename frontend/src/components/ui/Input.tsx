import { useId, type ComponentProps } from "react";

import { cn } from "@/lib/cn";

export interface InputProps extends ComponentProps<"input"> {
  label?: string;
  hint?: string;
  error?: string | null;
}

export function Input({ label, hint, error, className, id, ...rest }: InputProps) {
  const generatedId = useId();
  const inputId = id ?? generatedId;
  return (
    <div className="flex flex-col gap-1.5">
      {label ? (
        <label htmlFor={inputId} className="text-sm font-medium text-ink">
          {label}
        </label>
      ) : null}
      <input
        id={inputId}
        aria-invalid={error ? true : undefined}
        aria-describedby={hint || error ? `${inputId}-note` : undefined}
        className={cn(
          "h-12 w-full rounded-control border border-line bg-surface px-4 text-[15px] text-ink shadow-[inset_0_1px_0_rgba(23,18,14,0.03)] transition-colors placeholder:text-muted/80",
          "focus:border-orange focus:outline-none focus:ring-2 focus:ring-orange/20",
          error && "border-danger focus:border-danger focus:ring-danger/15",
          className,
        )}
        {...rest}
      />
      {error ? (
        <p id={`${inputId}-note`} className="text-xs font-medium text-danger" role="alert">
          {error}
        </p>
      ) : hint ? (
        <p id={`${inputId}-note`} className="text-xs text-muted">
          {hint}
        </p>
      ) : null}
    </div>
  );
}
