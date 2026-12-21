import { BrainCircuit, FlaskConical, Sigma, Sparkles, AlertTriangle } from 'lucide-react'
import { Badge } from './Badge'

const META = {
  ml: { tone: 'cyan', icon: BrainCircuit, label: 'Model' },
  model: { tone: 'cyan', icon: BrainCircuit, label: 'Model' },
  heuristic: { tone: 'neutral', icon: Sigma, label: 'Heuristic' },
  mock: { tone: 'warning', icon: FlaskConical, label: 'Mock' },
  ai: { tone: 'violet', icon: Sparkles, label: 'AI generated' },
  fallback: { tone: 'warning', icon: AlertTriangle, label: 'Fallback' },
}

export function SourceBadge({ source = 'heuristic', label, className = '' }) {
  const key = String(source || 'heuristic').toLowerCase()
  const meta = META[key] || META.heuristic
  return (
    <Badge tone={meta.tone} icon={meta.icon} className={className}>
      {label || meta.label}
    </Badge>
  )
}
