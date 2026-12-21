import { NavLink, useLocation } from 'react-router-dom'
import { motion, useReducedMotion } from 'framer-motion'
import {
  Activity,
  BarChart3,
  BookOpen,
  Brain,
  CalendarClock,
  FlaskConical,
  History,
  LayoutDashboard,
  Layers,
  LogOut,
  PanelLeftClose,
  PanelLeftOpen,
  Shield,
  ShieldCheck,
  Sparkles,
  Wand2,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { useAuth } from '../../context/AuthContext'
import { api } from '../../services/api'
import { springSnappy, springSoft } from '../../motion/variants'
import { ThemeToggle } from '../ui/ThemeToggle'
import { DemoBadge } from './DemoBadge'

export const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/workspace', label: 'Workspace', icon: Layers },
  { to: '/topics', label: 'Topics', icon: BookOpen },
  { to: '/history', label: 'Quiz History', icon: History },
  { to: '/retention', label: 'Retention', icon: Activity },
  { to: '/planner', label: 'Planner', icon: CalendarClock },
  { to: '/recommendations', label: 'AI Plans', icon: Wand2, accent: 'violet' },
  { to: '/tutor', label: 'AI Tutor', icon: Sparkles, accent: 'violet' },
  { to: '/performance', label: 'Performance', icon: BarChart3 },
  { to: '/evaluation', label: 'Evaluation', icon: ShieldCheck },
  { to: '/privacy', label: 'Privacy', icon: Shield },
]

export function Sidebar({ collapsed, onToggleCollapse }) {
  const { pathname } = useLocation()
  const { student, logout } = useAuth()
  const prefersReduced = useReducedMotion()
  const [demoMode, setDemoMode] = useState(false)

  useEffect(() => {
    let active = true
    api.getEvaluationSystem()
      .then((res) => { if (active) setDemoMode(Boolean(res?.demo_mode)) })
      .catch(() => { if (active) setDemoMode(false) })
    return () => { active = false }
  }, [])

  const items = demoMode
    ? [...NAV_ITEMS, { to: '/demo', label: 'Demo Controls', icon: FlaskConical }]
    : NAV_ITEMS

  const isActive = (item) => {
    if (item.end) return pathname === '/'
    return pathname === item.to || pathname.startsWith(`${item.to}/`)
  }

  return (
    <motion.aside
      initial={false}
      animate={{ width: collapsed ? 76 : 248 }}
      transition={prefersReduced ? { duration: 0 } : springSoft}
      className="hidden md:flex fixed top-0 left-0 bottom-0 z-30 flex-col border-r border-[var(--border)] bg-[var(--paper-side)] px-3 py-4 shrink-0 overflow-hidden"
      aria-label="Primary navigation"
    >
      {/* Brand header */}
      <div className={`flex items-center ${collapsed ? 'justify-center' : 'justify-between'} px-1.5 mb-6`}>
        <NavLink to="/" className="brand min-w-0 group">
          <span className="brand-icon">
            <Brain size={19} aria-hidden="true" />
          </span>
          {!collapsed ? (
            <span className="min-w-0">
              recall<span className="brand-dot">.</span>
              <small>STUDY NOTES &amp; REVISION</small>
            </span>
          ) : null}
        </NavLink>
      </div>

      {/* Navigation links */}
      <nav className="flex-1 space-y-1 overflow-y-auto pr-0.5">
        {items.map((item) => {
          const active = isActive(item)
          const Icon = item.icon
          const activeColor = item.accent === 'violet' ? 'var(--accent-violet)' : 'var(--accent-cyan)'
          return (
            <NavLink
              key={item.to}
              to={item.to}
              title={collapsed ? item.label : undefined}
              className={`relative flex items-center ${
                collapsed ? 'justify-center px-0' : 'px-3 gap-3'
              } h-11 rounded-xl text-sm font-medium transition-colors ${
                active
                  ? 'text-[var(--text)]'
                  : 'text-[var(--text-muted)] hover:text-[var(--text)] hover:bg-[var(--surface-2)]/60'
              }`}
            >
              {active ? (
                <motion.span
                  layoutId="sidebar-active"
                  transition={prefersReduced ? { duration: 0 } : springSnappy}
                  className="absolute inset-0 rounded-xl bg-[var(--surface-2)] border border-[var(--border-strong)]"
                  aria-hidden="true"
                />
              ) : null}
              <Icon
                className="relative z-10 h-5 w-5 shrink-0"
                style={active ? { color: activeColor } : undefined}
                aria-hidden="true"
              />
              {!collapsed ? (
                <span className="relative z-10 truncate">{item.label}</span>
              ) : null}
            </NavLink>
          )
        })}
      </nav>

      {/* Footer controls */}
      <div className="pt-4 border-t border-[var(--border)] space-y-3">
        {!collapsed ? (
          <div className="flex items-center justify-between px-1">
            <DemoBadge />
            <ThemeToggle />
          </div>
        ) : (
          <div className="flex flex-col items-center gap-2">
            <ThemeToggle />
          </div>
        )}

        {!collapsed && student ? (
          <div className="flex items-center justify-between gap-2 rounded-xl bg-[var(--surface-2)]/70 border border-[var(--border)] px-3 py-2">
            <div className="min-w-0">
              <p className="text-xs font-semibold text-[var(--text)] truncate">{student.name}</p>
              <p className="text-[11px] text-[var(--text-muted)] truncate">Student workspace</p>
            </div>
            <button
              type="button"
              onClick={logout}
              aria-label="Sign out"
              title="Sign out"
              className="p-1.5 rounded-lg text-[var(--text-muted)] hover:text-[var(--danger)] hover:bg-[var(--danger-soft)] cursor-pointer transition-colors"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        ) : collapsed ? (
          <button
            type="button"
            onClick={logout}
            aria-label="Sign out"
            title="Sign out"
            className="mx-auto flex h-9 w-9 items-center justify-center rounded-xl text-[var(--text-muted)] hover:text-[var(--danger)] hover:bg-[var(--danger-soft)] cursor-pointer transition-colors"
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
          </button>
        ) : null}

        <button
          type="button"
          onClick={onToggleCollapse}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          className={`flex items-center ${
            collapsed ? 'justify-center px-0' : 'px-3 gap-2.5'
          } w-full h-9 rounded-xl text-xs font-medium text-[var(--text-muted)] hover:text-[var(--text)] hover:bg-[var(--surface-2)] cursor-pointer transition-colors`}
        >
          {collapsed ? (
            <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
          ) : (
            <>
              <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
              <span>Collapse sidebar</span>
            </>
          )}
        </button>
      </div>
    </motion.aside>
  )
}
