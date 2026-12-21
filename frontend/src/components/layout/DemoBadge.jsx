import { FlaskConical } from 'lucide-react'
import { api } from '../../services/api'

export function DemoBadge({ compact = false, endpoint = null, className = '' }) {
  const showDemo = endpoint ? api.isMockedEndpoint(endpoint) : api.isMockMode
  if (!showDemo) return null
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border border-[var(--warning)]/35 bg-[var(--warning-soft)] px-2.5 py-0.5 text-[11px] font-medium text-[var(--warning)] whitespace-nowrap ${className}`}
      title={
        endpoint
          ? `Using mock fixture for ${endpoint} (VITE_USE_MOCKS=${api.mode})`
          : `Using local mock fixtures (VITE_USE_MOCKS=${api.mode})`
      }
    >
      <FlaskConical className="h-3 w-3 shrink-0" aria-hidden="true" />
      {compact ? 'Demo' : 'Demo data'}
    </span>
  )
}
