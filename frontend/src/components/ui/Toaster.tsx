import { AnimatePresence, motion } from "motion/react";
import { X } from "lucide-react";

import { cn } from "@/lib/cn";
import { dismissToast, useToasts } from "@/lib/toast";

const toneClasses: Record<string, string> = {
  default: "bg-ink text-cream",
  success: "bg-forest text-cream",
  error: "bg-[#7a1a12] text-cream",
};

export function Toaster() {
  const toasts = useToasts();
  return (
    <div
      aria-live="polite"
      aria-atomic="false"
      className="pointer-events-none fixed inset-x-0 bottom-[calc(88px+env(safe-area-inset-bottom))] z-[70] flex justify-center px-4"
    >
      <div className="flex w-full max-w-sm flex-col gap-2">
        <AnimatePresence initial={false}>
          {toasts.map((item) => (
            <motion.div
              key={item.id}
              layout
              initial={{ opacity: 0, y: 14, scale: 0.97 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 8, scale: 0.97 }}
              transition={{ duration: 0.2, ease: [0.32, 0.72, 0, 1] }}
              role={item.tone === "error" ? "alert" : "status"}
              className={cn(
                "pointer-events-auto flex items-center gap-3 rounded-control px-4 py-3 text-sm font-medium shadow-lift",
                toneClasses[item.tone],
              )}
            >
              <span className="flex-1">{item.message}</span>
              <button
                type="button"
                aria-label="Dismiss message"
                onClick={() => dismissToast(item.id)}
                className="-mr-1 inline-flex size-8 shrink-0 items-center justify-center rounded-full opacity-70 transition-opacity hover:bg-white/10 hover:opacity-100"
              >
                <X className="size-4" aria-hidden="true" />
              </button>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </div>
  );
}
