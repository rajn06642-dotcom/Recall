import { motion } from 'framer-motion'
import { AlertCircle, RefreshCw } from 'lucide-react'
import { scaleIn } from '../../motion/variants'
import { Button } from './Button'

export function ErrorState({
  title = 'Could not load data',
  message = 'Something went wrong while fetching this view. Please try again.',
  onRetry,
  className = '',
}) {
  return (
    <motion.div
      variants={scaleIn}
      initial="hidden"
      animate="visible"
      role="alert"
      className={`glass-card rounded-2xl p-6 border border-[var(--danger)]/30 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 ${className}`}
    >
      <div className="flex items-start gap-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[var(--danger-soft)] text-[var(--danger)]">
          <AlertCircle className="h-5 w-5" aria-hidden="true" />
        </div>
        <div>
          <h3 className="text-sm font-semibold text-[var(--text)]">{title}</h3>
          <p className="mt-1 text-sm text-[var(--text-muted)]">{message}</p>
        </div>
      </div>
      {onRetry ? (
        <Button variant="secondary" size="sm" onClick={onRetry} className="shrink-0">
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Retry
        </Button>
      ) : null}
    </motion.div>
  )
}
