import { NavLink, useLocation } from 'react-router-dom'
import { motion, useReducedMotion } from 'framer-motion'
import { NAV_ITEMS } from './navigation'
import { Menu } from 'lucide-react'
import { useState } from 'react'
import { Modal } from '../ui/Modal'
import { springSnappy } from '../../motion/variants'

export function MobileTabBar() {
  const { pathname } = useLocation()
  const prefersReduced = useReducedMotion()

  const isActive = (item) => {
    if (item.end) return pathname === '/'
    return pathname === item.to || pathname.startsWith(`${item.to}/`)
  }

  const [open, setOpen] = useState(false)
  const primaryItems = NAV_ITEMS.filter(item => ['/', '/topics', '/planner', '/tutor'].includes(item.to))

  return (
    <>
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
                {item.label === 'Dashboard' ? 'Home' : item.label === 'AI Tutor' ? 'Tutor' : item.to === '/planner' ? 'Planner' : item.label}
              </span>
            </NavLink>
          )
        })}
        <button type="button" onClick={() => setOpen(true)} className="flex flex-col items-center justify-center gap-1 !text-[10px]">
          <Menu size={20} /> More
        </button>
      </div>
    </nav>
      <Modal open={open} onClose={() => setOpen(false)} title="Study menu">
        <div className="grid grid-cols-2 gap-2">
          {NAV_ITEMS.map(({to, label, icon: Icon}) => (
            <NavLink key={to} to={to} onClick={() => setOpen(false)} className="flex gap-2 items-center rounded-lg p-3 text-sm bg-[var(--surface-2)]">
              <Icon size={16} /> {label}
            </NavLink>
          ))}
        </div>
      </Modal>
    </>
  )
}
