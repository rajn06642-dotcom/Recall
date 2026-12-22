import { useState } from 'react'
import { Clock } from 'lucide-react'
import { LEVEL_ORDER, LEVELS } from '../../../config/levels'
import { useToast } from '../../../context/ToastContext'
import { api } from '../../../services/api'
import { Button } from '../../ui/Button'
import { Modal } from '../../ui/Modal'

export function StudyLoggerModal({ open, onClose, topics = [], onLogged }) {
  const { pushToast } = useToast()
  const [topicId, setTopicId] = useState(topics[0]?.topic_id || 'python-fundamentals')
  const [level, setLevel] = useState('beginner')
  const [sessionType, setSessionType] = useState('study')
  const [duration, setDuration] = useState(20)
  const [notes, setNotes] = useState('')
  const [saving, setSaving] = useState(false)

  const handleSave = async (e) => {
    e.preventDefault()
    setSaving(true)
    try {
      const res = await api.logSession({
        topic_id: topicId || topics[0]?.topic_id || 'python-fundamentals',
        level,
        session_type: sessionType,
        duration_minutes: Math.max(1, Number(duration) || 15),
        notes,
      })
      const saved = res?.session || res
      pushToast({
        title: 'Study session logged',
        description: `${saved?.duration_minutes ?? duration} min ${saved?.session_type ?? sessionType} event recorded.`,
        variant: 'success',
      })
      setNotes('')
      onLogged?.(res)
      onClose?.()
    } catch (err) {
      pushToast({
        title: 'Could not log session',
        description: err?.message || 'Please try again.',
        variant: 'error',
      })
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Log study or revision session"
      description="Logs your study or revision session and updates your topic retention & streak."
      footer={
        <>
          <Button variant="ghost" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" form="study-logger-form" loading={saving}>
            <Clock className="h-4 w-4" aria-hidden="true" />
            Save event
          </Button>
        </>
      }
    >
      <form id="study-logger-form" onSubmit={handleSave} className="space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label htmlFor="log-topic" className="block text-xs font-medium text-[var(--text-muted)] mb-1">
              Topic
            </label>
            <select
              id="log-topic"
              value={topicId}
              onChange={(e) => setTopicId(e.target.value)}
              className="w-full h-10 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] px-3 text-sm text-[var(--text)]"
            >
              {topics.map((t) => (
                <option key={t.topic_id} value={t.topic_id}>
                  {t.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="log-level" className="block text-xs font-medium text-[var(--text-muted)] mb-1">
              Level
            </label>
            <select
              id="log-level"
              value={level}
              onChange={(e) => setLevel(e.target.value)}
              className="w-full h-10 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] px-3 text-sm text-[var(--text)]"
            >
              {LEVEL_ORDER.map((lvl) => (
                <option key={lvl} value={lvl}>
                  {LEVELS[lvl].label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label htmlFor="log-type" className="block text-xs font-medium text-[var(--text-muted)] mb-1">
              Event type
            </label>
            <select
              id="log-type"
              value={sessionType}
              onChange={(e) => setSessionType(e.target.value)}
              className="w-full h-10 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] px-3 text-sm text-[var(--text)]"
            >
              <option value="study">Study</option>
              <option value="revision">Revision</option>
            </select>
          </div>
          <div>
            <label htmlFor="log-duration" className="block text-xs font-medium text-[var(--text-muted)] mb-1">
              Duration (minutes)
            </label>
            <input
              id="log-duration"
              type="number"
              min={1}
              max={300}
              value={duration}
              onChange={(e) => setDuration(e.target.value)}
              className="w-full h-10 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] px-3 text-sm text-[var(--text)] tabular-nums"
            />
          </div>
        </div>

        <div>
          <label htmlFor="log-notes" className="block text-xs font-medium text-[var(--text-muted)] mb-1">
            Notes (optional)
          </label>
          <textarea
            id="log-notes"
            rows={2}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="What did you practise?"
            className="w-full rounded-xl border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-sm text-[var(--text)]"
          />
        </div>
      </form>
    </Modal>
  )
}
