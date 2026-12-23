import { useMemo } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { formatDueLabel } from '../utils/format'
import { CalendarDays, Play, Sparkles, Brain, BookOpen } from 'lucide-react'
import { LEVEL_ORDER, LEVELS } from '../config/levels'
import { useAuth } from '../context/useAuth'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { ErrorState } from '../components/ui/ErrorState'
import { Gauge } from '../components/ui/Gauge'
import { PageTransition } from '../components/ui/PageTransition'
import { SkeletonCard } from '../components/ui/Skeleton'
import { Tabs } from '../components/ui/Tabs'

const LEVEL_TABS = LEVEL_ORDER.map((id) => ({ id, label: LEVELS[id].label }))

const periods = { 0: 'Today', 1: 'Tomorrow', 3: 'In 3 days', 7: 'In a week' }

function MemoryBars({ points }) {
  return (
    <figure className="space-y-5">
      <figcaption>
        <h2 className="text-lg font-semibold">What if I skip practice?</h2>
        <p className="mt-1 text-sm text-[var(--text-muted)]">
          Longer bars mean a better chance of remembering an answer.
        </p>
      </figcaption>
      <ul className="space-y-5">
        {points.map(({ days_ahead: day, recall }) => (
          <li key={day} className="grid grid-cols-[5rem_1fr_3rem] items-center gap-2 text-sm">
            <span className={day === 0 ? 'font-semibold' : 'text-[var(--text-muted)]'}>{periods[day]}</span>
            <div aria-hidden="true" className="h-4 overflow-hidden rounded-full bg-[var(--border)]">
              <div className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-cyan-400"
                style={{ width: recall + '%', opacity: day === 0 ? 1 : 0.75 }} />
            </div>
            <strong className="text-right tabular-nums">{recall}%</strong>
          </li>
        ))}
      </ul>
    </figure>
  )
}

export default function RetentionPage() {
  const { student } = useAuth()
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()
  const studentId = student?.id || 'demo-student-01'

  const topicsState = useAsync(() => api.getTopics(), [])
  const topics = useMemo(() => topicsState.data?.topics || [], [topicsState.data])
  const selectedTopicId = searchParams.get('topic') || topics[0]?.topic_id || 'python-fundamentals'
  const rawLevel = searchParams.get('level') || 'beginner'
  const selectedLevel = LEVELS[rawLevel] ? rawLevel : 'beginner'

  const predictionState = useAsync(
    () => api.getPrediction(studentId, selectedTopicId, selectedLevel),
    [studentId, selectedTopicId, selectedLevel]
  )

  const selectedTopic = topics.find((t) => t.topic_id === selectedTopicId)
  const prediction = predictionState.data

  const setSelection = (topicId, level) => {
    setSearchParams({ topic: topicId, level }, { replace: true })
  }

  const studied = prediction?.review_count > 0
  const locked = prediction?.unlocked === false
  const recall = studied ? prediction.retention_estimate : 0
  const due = formatDueLabel(prediction?.next_review_at)
  const reviewNow = due === 'Due today' || due.endsWith('overdue')
  const encoded = encodeURIComponent(selectedTopicId)
  const action = locked ? 'See how to unlock' : studied ? 'Practise now' : 'Take a first quiz'
  const advice = locked
    ? 'Open the topic to see which level to finish first.'
    : !studied
      ? 'Take a quiz or log a study session in Workspace to see your first estimate.'
      : reviewNow
        ? 'Try one question without looking at your notes. Then check your answer.'
        : 'Try a short quiz then to help the lesson stick.'
  const loading = predictionState.loading || topicsState.loading

  return (
    <PageTransition className="max-w-5xl mx-auto space-y-5 text-[var(--text)]">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">What do I remember?</h1>
          <p className="mt-2 text-sm text-[var(--text-muted)]">Pick a topic and level to see when to practise again.</p>
        </div>
        <Button size="sm" variant="secondary" onClick={() => navigate('/tutor?topic=' + encoded + '&level=' + selectedLevel)}>
          <Sparkles size={16} aria-hidden="true" /> Ask Flora
        </Button>
      </header>
      <div className="flex flex-wrap items-center gap-3">
        <select aria-label="Topic" className="h-11 min-w-0 w-full sm:w-auto sm:flex-1 rounded-xl border border-[var(--border)] px-3 text-sm bg-[var(--surface-solid)]"
          value={selectedTopicId} onChange={e => setSelection(e.target.value, selectedLevel)}>
          {topics.map(t => <option key={t.topic_id} value={t.topic_id}>{t.name}</option>)}
        </select>
        <Tabs items={LEVEL_TABS} activeId={selectedLevel} onChange={lvl => setSelection(selectedTopicId, lvl)}
          layoutId="retention-level-tabs" size="sm" />
      </div>

      {loading ? <SkeletonCard rows={6} /> : topicsState.error || predictionState.error ? (
        <ErrorState title="We couldn't load your progress" message={topicsState.error || predictionState.error}
          onRetry={topicsState.error ? topicsState.retry : predictionState.retry} />
      ) : prediction && (
        <>
          <Card tone="ai" spotlight={false} className="flex flex-wrap items-center justify-between gap-4 p-5 sm:p-6">
            <div className="flex items-start gap-3">
              <CalendarDays className="mt-1 shrink-0 text-[var(--accent-cyan)]" aria-hidden="true" />
              <div>
                <p className="text-sm text-[var(--text-muted)]">{selectedTopic?.name} &middot; {LEVELS[selectedLevel].label}</p>
                <h2 className="my-1 text-xl font-bold">
                  {locked ? 'This level is locked' : !studied ? 'Start here' : reviewNow ? 'Review today' : due === 'Tomorrow' ? 'Review tomorrow' : 'Review on ' + due}
                </h2>
                <p className="text-sm leading-relaxed text-[var(--text-muted)]">{advice}</p>
              </div>
            </div>
            <Button size="sm" onClick={() => navigate((locked ? '/topics/' : '/quiz/') + encoded + '?level=' + selectedLevel)}>
              <Play size={15} aria-hidden="true" /> {action}
            </Button>
          </Card>
          <div className="grid gap-5 lg:grid-cols-[1.8fr_1fr]">
            <Card spotlight={false} className="p-5 sm:p-6 space-y-6">
              {studied ? (
                <>
                  <div>
                    <p className="text-sm font-semibold text-[var(--accent-cyan)]">Chance of remembering today</p>
                    <p className="mt-2 text-4xl font-bold tabular-nums">{recall}%</p>
                  </div>
                  <MemoryBars points={prediction.forecast || []} />
                  <p className="text-xs text-[var(--text-muted)]">These numbers are estimates. Your quiz score may be different.</p>
                </>
              ) : (
                <div className="flex min-h-56 flex-col items-center justify-center gap-3 text-center">
                  <Brain size={44} className="text-[var(--accent-violet)]" aria-hidden="true" />
                  <h2 className="text-lg font-semibold">No practice yet</h2>
                  <p className="max-w-sm text-sm leading-relaxed text-[var(--text-muted)]">
                    After you practise, this chart will show how much you might remember over the next week.
                  </p>
                  {!locked && <Button variant="secondary" size="sm" onClick={() => navigate('/workspace')}>Log study time</Button>}
                </div>
              )}
            </Card>
            <Card spotlight={false} className="flex flex-col items-center justify-center gap-4 p-5 text-center">
              <h2 className="text-lg font-semibold">Chance of forgetting</h2>
              <Gauge probability={studied ? (100 - recall) / 100 : 0} risk={studied ? prediction.risk : 'low'}
                label={studied ? 'Estimated risk today' : 'Waiting for your first practice'} />
              <p className="max-w-xs text-sm leading-relaxed text-[var(--text-muted)]">
                {!studied ? 'The dial starts at zero. We need a little practice to estimate your risk.'
                  : prediction.today_day === 0 ? 'You practised today. Trying again on another day helps it stick.'
                    : 'You last practised ' + (prediction.today_day === 1 ? 'yesterday' : prediction.today_day + ' days ago') + '. The longer you wait, the easier it is to forget.'}
              </p>
            </Card>
          </div>
          <Button variant="secondary" size="sm" onClick={() => navigate('/planner')}>
            <BookOpen size={16} aria-hidden="true" /> Open Revision Planner
          </Button>
        </>
      )}
    </PageTransition>
  )
}
