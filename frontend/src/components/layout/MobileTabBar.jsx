import { NavLink, useLocation } from 'react-router-dom'
import { motion, useReducedMotion } from 'framer-motion'
import { NAV_ITEMS } from './Sidebar'
import { springSnappy } from '../../motion/variants'

export function MobileTabBar() {
  const { pathname } = useLocation()
  const prefersReduced = useReducedMotion()

  const isActive = (item) => {
    if (item.end) return pathname === '/'
    return pathname === item.to || pathname.startsWith(`${item.to}/`)
  }

  const primaryItems = NAV_ITEMS.slice(0, 5)

  return (
    <nav
      aria-label="Mobile navigation"
      className="md:hidden fixed bottom-0 left-0 right-0 z-40 border-t border-[var(--border)] bg-[var(--surface-solid)]/92 backdrop-blur-xl px-2 pb-[env(safe-area-inset-bottom)]"
    >
      <div className="grid grid-cols-5 h-16">
        {primaryItems.map((item) => {
          const active = isActive(item)
          const Icon = item.icon
          const color = item.accent === 'violet' ? 'var(--accent-violet)' : 'var(--accent-cyan)'
          return (
            <NavLink
              key={item.to}
              to={item.to}
              className="relative flex flex-col items-center justify-center gap-1 text-[10px] font-medium"
            >
              {active ? (
                <motion.span
                  layoutId="mobile-tab-indicator"
                  transition={prefersReduced ? { duration: 0 } : springSnappy}
                  className="absolute top-0 h-0.5 w-8 rounded-full"
                  style={{ backgroundColor: color }}
                  aria-hidden="true"
                />
              ) : null}
              <Icon
                className="h-5 w-5"
                style={{ color: active ? color : 'var(--text-muted)' }}
                aria-hidden="true"
              />
              <span style={{ color: active ? 'var(--text)' : 'var(--text-muted)' }}>
                {item.label === 'Dashboard' ? 'Home' : item.label === 'AI Tutor' ? 'Tutor' : item.label}
              </span>
            </NavLink>
          )
        })}
      </div>
    </nav>
  )
}
