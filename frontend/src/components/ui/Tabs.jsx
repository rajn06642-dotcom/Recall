import { motion, useReducedMotion } from 'framer-motion'
import { springSnappy } from '../../motion/variants'

export function Tabs({
  items = [],
  activeId,
  onChange,
  layoutId = 'active-tab-pill',
  className = '',
  size = 'md',
}) {
  const prefersReduced = useReducedMotion()
  const pad = size === 'sm' ? 'px-3 py-1.5 text-xs' : 'px-3.5 py-2 text-xs sm:text-sm'

  return (
    <div
      role="tablist"
      className={`inline-flex flex-wrap items-center gap-1 rounded-2xl border border-[var(--border)] bg-[var(--surface-2)] p-1 ${className}`}
    >
      {items.map((item) => {
        const isActive = item.id === activeId
        const Icon = item.icon
        return (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={isActive}
            onClick={() => onChange(item.id)}
            className={`relative rounded-xl font-medium transition-colors cursor-pointer whitespace-nowrap flex items-center gap-1.5 ${pad} ${
              isActive
                ? 'text-[var(--text)]'
                : 'text-[var(--text-muted)] hover:text-[var(--text)]'
            }`}
          >
            {isActive ? (
              <motion.span
                layoutId={layoutId}
                transition={prefersReduced ? { duration: 0 } : springSnappy}
                className="absolute inset-0 rounded-xl bg-[var(--surface-solid)] border border-[var(--border-strong)] shadow-sm"
                aria-hidden="true"
              />
            ) : null}
            <span className="relative z-10 inline-flex items-center gap-1.5">
              {Icon ? <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" /> : null}
              {item.label}
            </span>
          </button>
        )
      })}
    </div>
  )
}
