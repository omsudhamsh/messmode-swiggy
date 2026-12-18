import type { CSSProperties } from "react";

import { cn } from "@/lib/cn";

export interface SliderProps {
  value: number;
  min: number;
  max: number;
  step?: number;
  onChange: (value: number) => void;
  ariaLabel: string;
  ariaValueText?: string;
  className?: string;
}

/** Native range input styled as an orange progress track (44px touch target). */
export function Slider({
  value,
  min,
  max,
  step = 5,
  onChange,
  ariaLabel,
  ariaValueText,
  className,
}: SliderProps) {
  const clamped = Math.min(max, Math.max(min, value));
  const progress = max === min ? 0 : ((clamped - min) / (max - min)) * 100;
  return (
    <input
      type="range"
      min={min}
      max={max}
      step={step}
      value={clamped}
      onChange={(event) => onChange(Number(event.target.value))}
      aria-label={ariaLabel}
      aria-valuetext={ariaValueText ?? `₹${clamped}`}
      className={cn("range-orange", className)}
      style={{ "--range-progress": `${progress}%` } as CSSProperties}
    />
  );
}
