import { motion } from 'framer-motion'
import { Inbox } from 'lucide-react'
import { scaleIn } from '../../motion/variants'
import { Button } from './Button'

export function EmptyState({
  icon: Icon = Inbox,
  title = 'Nothing here yet',
  description = 'Once data is available, it will appear right here.',
  actionLabel,
  onAction,
  className = '',
}) {
  return (
    <motion.div
      variants={scaleIn}
      initial="hidden"
      animate="visible"
      className={`glass-card rounded-2xl p-8 text-center flex flex-col items-center justify-center ${className}`}
    >
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-[var(--surface-2)] text-[var(--text-muted)] border border-[var(--border)]">
        <Icon className="h-6 w-6" aria-hidden="true" />
      </div>
      <h3 className="text-base font-semibold text-[var(--text)]">{title}</h3>
      <p className="mt-1.5 max-w-sm text-sm text-[var(--text-muted)]">{description}</p>
      {actionLabel && onAction ? (
        <Button variant="secondary" size="sm" onClick={onAction} className="mt-5">
          {actionLabel}
        </Button>
      ) : null}
    </motion.div>
  )
}
