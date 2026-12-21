import { useState } from 'react'
import { NavLink } from 'react-router-dom'
import { Brain, LogOut } from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import { ThemeToggle } from '../ui/ThemeToggle'
import { DemoBadge } from './DemoBadge'
import { Sidebar } from './Sidebar'
import { MobileTabBar } from './MobileTabBar'

export function NeuralBackground() {
  return (
    <div className="neural-mesh" aria-hidden="true">
      <div className="mesh-blob mesh-blob-1" />
      <div className="mesh-blob mesh-blob-2" />
      <div className="mesh-blob mesh-blob-3" />
    </div>
  )
}

export function AppShell({ children }) {
  const [collapsed, setCollapsed] = useState(false)
  const { logout } = useAuth()

  return (
    <div className="relative min-h-screen w-full">
      <NeuralBackground />
      <Sidebar collapsed={collapsed} onToggleCollapse={() => setCollapsed((c) => !c)} />

      {/* Mobile top bar */}
      <header className="md:hidden sticky top-0 z-30 flex items-center justify-between border-b border-[var(--border)] bg-[var(--paper-side)] px-4 h-14">
        <NavLink to="/" className="brand !text-lg">
          <span className="brand-icon !h-8 !w-8">
            <Brain size={16} aria-hidden="true" />
          </span>
          <span>
            recall<span className="brand-dot">.</span>
          </span>
        </NavLink>
        <div className="flex items-center gap-2">
          <DemoBadge compact />
          <ThemeToggle />
          <button
            type="button"
            onClick={logout}
            aria-label="Sign out"
            className="flex h-9 w-9 items-center justify-center rounded-xl border border-[var(--border)] bg-[var(--surface-2)] text-[var(--text-muted)]"
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      </header>

      <main
        className={`relative z-10 min-h-screen pb-24 md:pb-10 md:transition-[margin-left] md:duration-200 md:ease-out ${
          collapsed ? 'md:ml-[76px]' : 'md:ml-[248px]'
        }`}
      >
        <div className="mx-auto w-full max-w-[1280px] px-4 sm:px-6 lg:px-8 pt-6">
          {children}
        </div>
      </main>

      <MobileTabBar />
    </div>
  )
}
