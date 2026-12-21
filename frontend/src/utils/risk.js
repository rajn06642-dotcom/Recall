export const RISK_META = {
  low: {
    key: 'low',
    label: 'Low risk',
    shortLabel: 'Low',
    color: 'var(--success)',
    softBg: 'var(--success-soft)',
    order: 3,
    description: 'Memory trace looks stable based on current inputs.',
  },
  medium: {
    key: 'medium',
    label: 'Medium risk',
    shortLabel: 'Medium',
    color: 'var(--warning)',
    softBg: 'var(--warning-soft)',
    order: 2,
    description: 'A timely review can reinforce this topic soon.',
  },
  high: {
    key: 'high',
    label: 'High risk',
    shortLabel: 'High',
    color: 'var(--danger)',
    softBg: 'var(--danger-soft)',
    order: 1,
    description: 'Elevated forgetting risk — prioritize revising soon.',
  },
}

export function getRiskMeta(risk) {
  const normalized = String(risk || 'medium').toLowerCase()
  return RISK_META[normalized] || RISK_META.medium
}

export function riskFromProbability(probability) {
  if (probability >= 0.6) return 'high'
  if (probability >= 0.35) return 'medium'
  return 'low'
}

export function sortByRisk(items) {
  return [...items].sort((a, b) => {
    const diff = getRiskMeta(a.risk).order - getRiskMeta(b.risk).order
    if (diff !== 0) return diff
    return (b.probability || 0) - (a.probability || 0)
  })
}
