export function formatPercent(value, decimals = 0) {
  if (typeof value !== 'number' || Number.isNaN(value)) return '—'
  const pct = value <= 1 && value >= 0 && decimals === 0 && value !== 1 && value !== 0
    ? value * 100
    : value
  return `${pct.toFixed(decimals)}%`
}

export function normalizePct(value) {
  if (typeof value !== 'number' || Number.isNaN(value)) return 0
  return value > 0 && value <= 1 ? Math.round(value * 100) : Math.round(value)
}

export function formatShortDate(isoDate) {
  if (!isoDate) return '—'
  const date = new Date(isoDate)
  if (Number.isNaN(date.getTime())) return isoDate
  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
}

export function formatTodayHeading() {
  return new Date().toLocaleDateString('en-US', {
    weekday: 'long',
    month: 'long',
    day: 'numeric',
  })
}

export function formatRelativeDays(days) {
  if (typeof days !== 'number' || Number.isNaN(days)) return '—'
  if (days === 0) return 'Revised today'
  if (days === 1) return '1 day ago'
  return `${days} days ago`
}

export function formatDueLabel(isoDate) {
  if (!isoDate) return 'Scheduled'
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  const target = new Date(`${isoDate}T00:00:00`)
  if (Number.isNaN(target.getTime())) return isoDate
  const diff = Math.round((target - today) / (1000 * 60 * 60 * 24))
  if (diff < 0) return `${Math.abs(diff)}d overdue`
  if (diff === 0) return 'Due today'
  if (diff === 1) return 'Tomorrow'
  return target.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })
}

export function safeGetStorage(key, fallback = null) {
  try {
    const val = window.localStorage.getItem(key)
    return val === null ? fallback : val
  } catch {
    return fallback
  }
}

export function safeSetStorage(key, value) {
  try {
    window.localStorage.setItem(key, value)
  } catch {
    // Ignore storage quota or privacy mode errors
  }
}

export function safeRemoveStorage(key) {
  try {
    window.localStorage.removeItem(key)
  } catch {
    // Ignore storage access errors
  }
}
