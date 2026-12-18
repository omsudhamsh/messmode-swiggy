import { motion, useReducedMotion } from "motion/react";
import { ArrowLeft } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import { cn } from "@/lib/cn";

export function Screen({
  children,
  className,
  wide = false,
}: {
  children: ReactNode;
  className?: string;
  wide?: boolean;
}) {
  const reduceMotion = useReducedMotion();
  return (
    <motion.div
      initial={reduceMotion ? { opacity: 0 } : { opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: reduceMotion ? 0.12 : 0.28, ease: [0.32, 0.72, 0, 1] }}
      className={cn("px-5 pt-5 pb-6", wide ? "mx-auto w-full max-w-3xl md:px-8 md:pt-8" : "w-full", className)}
    >
      {children}
    </motion.div>
  );
}

export function BackButton({ to, label = "Back" }: { to: string; label?: string }) {
  return (
    <Link
      to={to}
      aria-label={label}
      className="inline-flex size-11 items-center justify-center rounded-full border border-line bg-surface text-ink transition-colors hover:border-ink/25 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-orange"
    >
      <ArrowLeft className="size-[18px]" aria-hidden="true" />
    </Link>
  );
}

export function PageHeader({
  eyebrow,
  title,
  subtitle,
  backTo,
  right,
  className,
}: {
  eyebrow?: string;
  title: string;
  subtitle?: string;
  backTo?: string;
  right?: ReactNode;
  className?: string;
}) {
  return (
    <header className={cn("mb-5", className)}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          {backTo ? (
            <div className="mb-3">
              <BackButton to={backTo} />
            </div>
          ) : null}
          {eyebrow ? <p className="micro text-orange">{eyebrow}</p> : null}
          <h1
            className={cn(
              "font-display text-[28px] font-extrabold leading-[1.08] tracking-[-0.03em] text-ink",
              eyebrow && "mt-1.5",
            )}
          >
            {title}
          </h1>
          {subtitle ? <p className="mt-2 max-w-[46ch] text-sm leading-relaxed text-ink-2">{subtitle}</p> : null}
        </div>
        {right ? <div className="shrink-0">{right}</div> : null}
      </div>
    </header>
  );
}

export function SectionLabel({ children, className }: { children: ReactNode; className?: string }) {
  return <p className={cn("micro mb-2.5 text-muted", className)}>{children}</p>;
}
