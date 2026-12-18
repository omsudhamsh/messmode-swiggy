import { useId } from "react";

import { cn } from "@/lib/cn";

export interface OtpInputProps {
  value: string;
  onChange: (next: string) => void;
  onComplete?: (code: string) => void;
  length?: number;
  label?: string;
  error?: string | null;
  disabled?: boolean;
  autoFocus?: boolean;
}

/** One large numeric field styled for 6-digit email codes; works with OS autofill. */
export function OtpInput({
  value,
  onChange,
  onComplete,
  length = 6,
  label = "6-digit code",
  error,
  disabled = false,
  autoFocus = false,
}: OtpInputProps) {
  const id = useId();
  const digits = value.replace(/\D/g, "").slice(0, length);
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-medium text-ink">
        {label}
      </label>
      <input
        id={id}
        type="text"
        inputMode="numeric"
        autoComplete="one-time-code"
        pattern="[0-9]*"
        maxLength={length}
        placeholder={"•".repeat(length)}
        value={digits}
        disabled={disabled}
        autoFocus={autoFocus}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${id}-error` : undefined}
        onChange={(event) => {
          const next = event.target.value.replace(/\D/g, "").slice(0, length);
          onChange(next);
          if (next.length === length && onComplete) onComplete(next);
        }}
        className={cn(
          "h-14 w-full rounded-control border border-line bg-surface px-4 text-center font-mono text-[22px] font-semibold tracking-[0.42em] text-ink placeholder:text-sand",
          "focus:border-orange focus:outline-none focus:ring-2 focus:ring-orange/20",
          error && "border-danger focus:border-danger focus:ring-danger/15",
        )}
      />
      {error ? (
        <p id={`${id}-error`} className="text-xs font-medium text-danger" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}
