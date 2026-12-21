import { AlertOctagon, AlertTriangle, ShieldCheck, Sparkles, Database } from 'lucide-react'
import { getRiskMeta } from '../../utils/risk'

const TONE_CLASSES = {
  neutral: 'bg-[var(--surface-2)] text-[var(--text-muted)] border-[var(--border)]',
  cyan: 'bg-[var(--accent-cyan-soft)] text-[var(--accent-cyan)] border-[var(--accent-cyan)]/30',
  violet: 'bg-[var(--accent-violet-soft)] text-[var(--accent-violet)] border-[var(--accent-violet)]/30',
  success: 'bg-[var(--success-soft)] text-[var(--success)] border-[var(--success)]/30',
  warning: 'bg-[var(--warning-soft)] text-[var(--warning)] border-[var(--warning)]/30',
  danger: 'bg-[var(--danger-soft)] text-[var(--danger)] border-[var(--danger)]/30',
}

export function Badge({ tone = 'neutral', icon: Icon, className = '', children }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${
        TONE_CLASSES[tone] || TONE_CLASSES.neutral
      } ${className}`}
    >
      {Icon ? <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" /> : null}
      {children}
    </span>
  )
}

export function RiskBadge({ risk = 'medium', compact = false, className = '' }) {
  const meta = getRiskMeta(risk)
  const Icon =
    meta.key === 'high' ? AlertOctagon : meta.key === 'low' ? ShieldCheck : AlertTriangle
  const tone = meta.key === 'high' ? 'danger' : meta.key === 'low' ? 'success' : 'warning'
  const pulse = meta.key === 'high' ? 'risk-high-pulse' : ''

  return (
    <Badge tone={tone} icon={Icon} className={`${pulse} ${className}`}>
      {compact ? meta.shortLabel : meta.label}
    </Badge>
  )
}

export function AiGeneratedBadge({ className = '' }) {
  return (
    <Badge tone="violet" icon={Sparkles} className={className}>
      AI generated
    </Badge>
  )
}

export function PrototypeBadge({ label = 'Prototype Capability', className = '' }) {
  return (
    <Badge tone="neutral" icon={Database} className={className}>
      {label}
    </Badge>
  )
}
