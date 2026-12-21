import { AnimatePresence, motion } from 'framer-motion'
import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react'
import { springSnappy } from '../../motion/variants'

const VARIANT_META = {
  success: { icon: CheckCircle2, color: 'var(--success)' },
  error: { icon: AlertCircle, color: 'var(--danger)' },
  warning: { icon: AlertCircle, color: 'var(--warning)' },
  info: { icon: Info, color: 'var(--accent-cyan)' },
}

export function ToastViewport({ toasts = [], onDismiss }) {
  return (
    <div
      className="fixed bottom-20 md:bottom-5 right-4 z-[60] flex flex-col gap-2.5 w-[calc(100vw-2rem)] max-w-sm pointer-events-none"
      aria-live="polite"
      aria-atomic="false"
    >
      <AnimatePresence mode="popLayout">
        {toasts.map((toast) => {
          const meta = VARIANT_META[toast.variant] || VARIANT_META.info
          const Icon = meta.icon
          return (
            <motion.div
              key={toast.id}
              layout
              initial={{ opacity: 0, x: 32, scale: 0.96 }}
              animate={{ opacity: 1, x: 0, scale: 1 }}
              exit={{ opacity: 0, x: 24, scale: 0.96 }}
              transition={springSnappy}
              className="pointer-events-auto flex items-start gap-3 rounded-2xl border border-[var(--border-strong)] bg-[var(--surface-solid)] p-3.5 shadow-xl"
            >
              <Icon
                className="h-5 w-5 shrink-0 mt-0.5"
                style={{ color: meta.color }}
                aria-hidden="true"
              />
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium text-[var(--text)]">{toast.title}</p>
                {toast.description ? (
                  <p className="mt-0.5 text-xs text-[var(--text-muted)]">{toast.description}</p>
                ) : null}
              </div>
              <button
                type="button"
                onClick={() => onDismiss(toast.id)}
                aria-label="Dismiss notification"
                className="text-[var(--text-muted)] hover:text-[var(--text)] cursor-pointer p-0.5 rounded-lg"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </motion.div>
          )
        })}
      </AnimatePresence>
    </div>
  )
}
