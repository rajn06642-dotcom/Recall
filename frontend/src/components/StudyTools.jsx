import { Link, useLocation } from 'react-router-dom'
import { Bell, Timer } from 'lucide-react'
import { LEVEL_ORDER, LEVELS } from '../config/levels'
import { useClock, useStudySettings, useStudyStore } from '../hooks/useStudyTools'
import { pending, remaining } from '../utils/studyTools'

export const field = 'block mt-1 h-11 w-full min-w-0 rounded-xl border border-[var(--border-strong)] bg-[var(--surface-solid)] px-3 text-sm text-[var(--text)]'
export const subtle = 'text-sm leading-relaxed text-[var(--text-muted)]'
export const linkStyle = 'inline-flex items-center justify-center gap-2 rounded-xl border border-[var(--border-strong)] bg-[var(--surface-2)] px-3 py-2 text-sm font-semibold hover:text-[var(--accent-cyan)]'

export function TopicFields({ topics, value, change, disabled }) {
  return <fieldset disabled={disabled} className="grid min-w-0 gap-3 sm:grid-cols-[1.5fr_1fr] text-sm">
    <label className="min-w-0">Topic
      <select className={field} required value={value.topic} onChange={e => change({ ...value, topic: e.target.value })}>
        {topics.map(t => <option key={t.topic_id} value={t.topic_id}>{t.name}</option>)}
      </select>
    </label>
    <label>Level
      <select className={field} value={value.level} onChange={e => change({ ...value, level: e.target.value })}>
        {LEVEL_ORDER.map(l => <option key={l} value={l}>{LEVELS[l].label}</option>)}
      </select>
    </label>
  </fieldset>
}

export function StudyAlerts() {
  const [rows] = useStudyStore('reminders')
  const [prefs] = useStudySettings()
  const [timer] = useStudyStore('timer')
  const now = useClock()
  const { pathname } = useLocation()
  const due = rows?.filter(r => pending(r) && r.due <= now)
  return <>
    {prefs.alerts && due?.length > 0 && pathname !== '/reminders' && <Link to="/reminders" className={linkStyle + ' mb-4 mr-2'}>
      <Bell size={16} /><span role="status">Time to review {due[0].name}{due.length > 1 && ' +' + (due.length - 1)}</span>
    </Link>}
    {timer && pathname !== '/focus' && <Link to="/focus" className={linkStyle + ' mb-4'}>
      <Timer size={16} /><span role="status">{timer.rest ? 'Break' : 'Focus'} {remaining(timer, now) === 0 ? 'finished' : timer.end ? 'in progress' : 'paused'}</span>
    </Link>}
  </>
}