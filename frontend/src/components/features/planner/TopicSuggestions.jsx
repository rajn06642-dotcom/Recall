import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Flag, Play, Sparkles } from 'lucide-react'
import { LEVEL_ORDER, LEVELS } from '../../../config/levels'
import { useAuth } from '../../../context/useAuth'
import { useToast } from '../../../context/useToast'
import { useAsync } from '../../../hooks/useAsync'
import { api } from '../../../services/api'
import { formatShortDate } from '../../../utils/format'
import { Badge, RiskBadge } from '../../ui/Badge'
import { Button } from '../../ui/Button'
import { Card } from '../../ui/Card'
import { LevelBadge } from '../../ui/LevelBadge'
import { SourceBadge } from '../../ui/SourceBadge'
import { Timeline } from '../../ui/Timeline'

export function TopicSuggestions() {
  const { student } = useAuth()
  const { pushToast } = useToast()
  const navigate = useNavigate()
  const studentId = student?.id || 'demo-student-01'

  const topicsState = useAsync(() => api.getTopics(), [])
  const historyState = useAsync(() => api.listRecommendations(studentId), [studentId])
  const topics = topicsState.data?.topics || []

  const [topicId, setTopicId] = useState('python-fundamentals')
  const [level, setLevel] = useState('beginner')
  const [current, setCurrent] = useState(null)
  const [generating, setGenerating] = useState(false)

  const handleGenerate = async () => {
    setGenerating(true)
    try {
      const res = await api.getRecommendation({ topic_id: topicId, level })
      setCurrent(res)
      historyState.retry()
    } catch (err) {
      pushToast({ title: 'Generation failed', description: err?.message || 'Try again.', variant: 'error' })
    } finally {
      setGenerating(false)
    }
  }

  const handleReport = async (itemId) => {
    try {
      await api.submitFeedback({
        item_type: 'recommendation',
        item_id: itemId || `${topicId}-${level}`,
        rating: 'flag',
        flag_reason: 'User flagged AI recommendation',
      })
      pushToast({ title: 'Issue reported', description: 'Logged for Responsible AI review.', variant: 'info' })
    } catch (err) {
      pushToast({ title: 'Could not send feedback', description: err.message, variant: 'error' })
    }
  }

  const history = historyState.data?.recommendations || []
  const planTimeline = (current?.revision_plan || []).map((step, i) => ({
    id: `${step.day}-${i}`,
    title: step.day,
    meta: `${step.minutes} min`,
    description: step.activity,
    dotColor: 'var(--accent-violet)',
  }))

  return (
    <div className="space-y-4 pt-4">
      <p className="text-sm text-[var(--text-muted)]">Choose a topic for extra practice. These ideas won&apos;t change your schedule.</p>
      <Card tone="ai" spotlight={false} className="p-5 flex flex-col xl:flex-row xl:items-end gap-3">
        <div className="min-w-0 flex-1">
          <label htmlFor="rec-topic" className="block text-xs text-[var(--text-muted)] mb-1">Topic</label>
          <select id="rec-topic" value={topicId} disabled={generating} onChange={(e) => { setTopicId(e.target.value); setCurrent(null) }} className="w-full h-10 rounded-xl border border-[var(--border)] bg-[var(--surface-solid)] px-3 text-sm text-[var(--text)]">
            {topics.length ? topics.map((t) => <option key={t.topic_id} value={t.topic_id}>{t.name}</option>) : <option value={topicId}>Python Fundamentals</option>}
          </select>
        </div>
        <div className="sm:w-44">
          <label htmlFor="rec-level" className="block text-xs text-[var(--text-muted)] mb-1">Level</label>
          <select id="rec-level" value={level} disabled={generating} onChange={(e) => { setLevel(e.target.value); setCurrent(null) }} className="w-full h-10 rounded-xl border border-[var(--border)] bg-[var(--surface-solid)] px-3 text-sm text-[var(--text)]">
            {LEVEL_ORDER.map((lvl) => <option key={lvl} value={lvl}>{LEVELS[lvl].label}</option>)}
          </select>
        </div>
        <Button variant="ai" loading={generating} onClick={handleGenerate} className="h-10">
          <Sparkles className="h-4 w-4" aria-hidden="true" />
          Get practice ideas
        </Button>
      </Card>

      {current ? (
        <Card tone="ai" spotlight={false} className="p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold text-[var(--text)]">{current.topic}</h2>
              <LevelBadge level={current.level} />
              <RiskBadge risk={current.risk} compact />
              {current.priority && <Badge tone="warning">{current.priority} priority</Badge>}
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              {!current.fallback && <SourceBadge source="ai" />}
              <Badge tone="neutral">
                {typeof current.generated_by === 'object' && current.generated_by !== null
                  ? `${current.generated_by.provider} · ${current.generated_by.model}`
                  : current.generated_by || current.provider}
              </Badge>
              {current.fallback ? <SourceBadge source="fallback" /> : null}
            </div>
          </div>

          <p className="text-sm text-[var(--text)] leading-relaxed">{current.recommendation}</p>

          <div className="space-y-2.5">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">Suggested practice</h3>
            <Timeline items={planTimeline} />
          </div>

          {current.practice_activities?.length ? (
            <div className="space-y-1.5">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">Practice activities</h3>
              <ul className="list-disc pl-5 text-xs sm:text-sm text-[var(--text-muted)] space-y-1">
                {current.practice_activities.map((p) => <li key={p}>{p}</li>)}
              </ul>
            </div>
          ) : null}

          <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-[var(--border)]">
            <p className="text-[11px] text-[var(--text-muted)] italic max-w-lg">{current.disclaimer}</p>
            <div className="flex flex-wrap items-center gap-2">
              <Button variant="ghost" size="sm" onClick={() => handleReport(current.id)}>
                <Flag className="h-3.5 w-3.5 text-[var(--warning)]" aria-hidden="true" />
                Report issue
              </Button>
              <Button size="sm" onClick={() => navigate(`/quiz/${encodeURIComponent(topicId)}?level=${current.level}`)}>
                <Play className="h-3.5 w-3.5" aria-hidden="true" />
                Take quiz
              </Button>
            </div>
          </div>
        </Card>
      ) : null}

      <Card className="p-5 sm:p-6 space-y-4">
        <h2 className="text-base font-semibold text-[var(--text)]">Saved practice ideas</h2>
        {history.length === 0 ? (
          <p className="text-xs text-[var(--text-muted)]">Your practice ideas will appear here.</p>
        ) : (
          <div className="space-y-2.5">
            {history.map((item, idx) => (
              <button
                key={item.id || idx}
                type="button"
                disabled={generating} onClick={() => { setTopicId(item.topic_id); setLevel(item.level); setCurrent(item) }}
                className="w-full text-left rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/60 hover:border-[var(--border-strong)] p-3.5 flex flex-wrap items-center justify-between gap-2 text-xs cursor-pointer transition-colors"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-[var(--text)]">
                      {item.topic || item.topic_name || item.topic_id}
                    </span>
                    <LevelBadge level={item.level} short />
                    <RiskBadge risk={item.risk} compact />
                    {item.fallback ? <SourceBadge source="fallback" /> : null}
                  </div>
                  <p className="text-[var(--text-muted)] line-clamp-2">
                    {item.recommendation || item.summary}
                  </p>
                </div>
                <span className="text-[var(--text-muted)] tabular-nums">{formatShortDate(item.created_at)}</span>
              </button>
            ))}
          </div>
        )}
      </Card>
    </div>
  )
}
