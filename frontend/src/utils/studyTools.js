export function localDate(ms) {
  const date = new Date(ms)
  return new Date(ms - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}

export function addDays(ms, days) {
  const d = new Date(ms)
  return d.setDate(d.getDate() + days)
}

export function pending(r) {
  return r.status === 'scheduled' || r.status === 'snoozed'
}

export function updateReminder(rows, id, action, now = Date.now()) {
  return rows.flatMap(r => {
    if (r.id !== id) return [r]
    if (action === 'delete') return []
    if (action === 'paused' || action === 'scheduled') return [{ ...r, status: action }]
    if (!pending(r)) return [r]
    if (['10m', '1h', 'tomorrow'].includes(action)) {
      const base = Math.max(now, r.due)
      const due = action === 'tomorrow' ? addDays(base, 1) : base + (action === '1h' ? 60 : 10) * 60000
      return [{ ...r, due, status: 'snoozed' }]
    }
    const finished = { ...r, status: action }
    if (!r.repeat) return [finished]
    // Recurrences follow the original local clock, even after a snooze.
    let due = r.anchor
    do { due = addDays(due, r.repeat) } while (due <= Math.max(now, r.due))
    return [finished, { ...r, id: r.id + '-' + due, due, anchor: due, status: 'scheduled' }]
  })
}

export function remaining(timer, now) {
  return Math.min(timer.minutes * 60000, Math.max(0, timer.end == null ? timer.left : timer.end - now))
}

export function studyOrder(topics) {
  return topics.flatMap(t => (t.levels || [])
    .filter(l => l.days_since_revision != null && Number.isFinite(l.retention_estimate))
    .map(l => ({ ...l, topic: t.topic_id, name: t.name })))
    .sort((a, b) => a.retention_estimate - b.retention_estimate ||
      (a.next_review_at || '').localeCompare(b.next_review_at || ''))
}

export function studyLink(path, item) {
  return path + '?' + new URLSearchParams({ topic: item.topic, level: item.level })
}
