import { useMemo, useState } from 'react'
import { TopicSuggestions } from '../components/features/planner/TopicSuggestions'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import { CalendarDays, CheckCircle2, Flame, List, Play, Check, RefreshCw } from 'lucide-react'
import { useAuth } from '../context/useAuth'
import { useToast } from '../context/useToast'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import { formatDueLabel } from '../utils/format'
import { PlannerItemRow } from '../components/features/planner/PlannerItemRow'
import { Badge, RiskBadge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { LevelBadge } from '../components/ui/LevelBadge'
import { PageTransition } from '../components/ui/PageTransition'
import { SkeletonCard } from '../components/ui/Skeleton'
import { Tabs } from '../components/ui/Tabs'

const VIEW_TABS = [
  { id: 'list', label: 'List view', icon: List },
  { id: 'week', label: 'Week view', icon: CalendarDays },
]

const LEVEL_FILTER_TABS = [
  { id: 'all', label: 'All' },
  { id: 'beginner', label: 'Beginner' },
  { id: 'intermediate', label: 'Intermediate' },
  { id: 'hard', label: 'Hard' },
]

const RISK_FILTER_TABS = [
  { id: 'all', label: 'All risk' },
  { id: 'high', label: 'High' },
  { id: 'medium', label: 'Medium' },
  { id: 'low', label: 'Low' },
]

export default function PlannerPage() {
  const { student } = useAuth()
  const { pushToast } = useToast()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [showTips, setShowTips] = useState(params.has('tips'))
  const studentId = student?.id || 'demo-student-01'

  const [view, setView] = useState('list')
  const [levelFilter, setLevelFilter] = useState('all')
  const [riskFilter, setRiskFilter] = useState('all')
  const [regenerating, setRegenerating] = useState(false)
  const [completingId, setCompletingId] = useState(null)
  const [dailyMinutes, setDailyMinutes] = useState(45)
  const [examDate, setExamDate] = useState('')
  const [targetRecall, setTargetRecall] = useState(0.70)

  const { data, setData, error, loading, retry } = useAsync(
    () => api.getPlan(studentId),
    [studentId]
  )

  const allItems = useMemo(() => data?.items || [], [data])
  const items = useMemo(
    () =>
      allItems.filter(
        (i) =>
          (levelFilter === 'all' || i.level === levelFilter) &&
          (riskFilter === 'all' || i.risk === riskFilter)
      ),
    [allItems, levelFilter, riskFilter]
  )

  const handleRegenerate = async () => {
    setRegenerating(true)
    try {
      const next = await api.regeneratePlan(studentId, {
        daily_minutes: Number(dailyMinutes) || 45,
        exam_date: examDate || null,
        target_recall: Number(targetRecall) || 0.70,
      })
      setData(next)
      pushToast({ title: 'Plan regenerated', description: 'Sorted by decision-engine priority.', variant: 'info' })
    } catch (err) {
      pushToast({ title: 'Could not regenerate', description: err?.message || 'Try again.', variant: 'error' })
    } finally {
      setRegenerating(false)
    }
  }

  const groupedByDate = useMemo(() => {
    const groups = {}
    items.forEach((item) => {
      if (!groups[item.due_date]) groups[item.due_date] = []
      groups[item.due_date].push(item)
    })
    return Object.entries(groups).sort(([a], [b]) => a.localeCompare(b))
  }, [items])

  const handleDone = async (itemId) => {
    setCompletingId(itemId)
    try {
      await api.completePlanItem(itemId)
      setData((prev) =>
        prev ? { ...prev, items: prev.items.filter((i) => i.id !== itemId) } : prev
      )
      pushToast({
        title: 'Revision completed',
        description: 'Great job reinforcing your memory trace.',
        variant: 'success',
      })
    } catch (err) {
      pushToast({
        title: 'Could not mark done',
        description: err?.message || 'Please try again.',
        variant: 'error',
      })
    } finally {
      setCompletingId(null)
    }
  }

  return (
    <PageTransition className="space-y-6">
      <header className="flex flex-col gap-4">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[var(--text)]">
              Revision Planner
            </h1>
          </div>
          <p className="text-sm text-[var(--text-muted)]">
            See what to review next. Set your study time and mark each task done as you go.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {data ? (
            <div className="inline-flex items-center gap-2 rounded-2xl border border-[var(--warning)]/30 bg-[var(--warning-soft)] px-3.5 py-2">
              <Flame className="h-4 w-4 text-[var(--warning)] flame-pulse" aria-hidden="true" />
              <span className="text-xs font-semibold tabular-nums text-[var(--text)]">
                {data.streak_days ?? 0}-day streak
              </span>
              {data.streak_target ? (
                <span className="text-[11px] text-[var(--text-muted)]">
                  Target: {data.streak_target}d
                </span>
              ) : null}
            </div>
          ) : null}
          <Tabs
            items={RISK_FILTER_TABS}
            activeId={riskFilter}
            onChange={setRiskFilter}
            layoutId="planner-risk-pill"
            size="sm"
          />
          <Tabs
            items={LEVEL_FILTER_TABS}
            activeId={levelFilter}
            onChange={setLevelFilter}
            layoutId="planner-level-pill"
            size="sm"
          />
          <label className="inline-flex items-center gap-1.5 rounded-xl border border-[var(--border)] bg-[var(--surface-solid)] px-2.5 py-1 text-xs text-[var(--text-muted)]">
            <span>Minutes a day</span>
            <input
              type="number"
              min={15}
              max={240}
              step={5}
              value={dailyMinutes}
              onChange={(e) => setDailyMinutes(e.target.value)}
              className="w-12 bg-transparent font-semibold text-[var(--text)] focus:outline-none"
              aria-label="Daily study budget in minutes"
            />
          </label>
          <label className="inline-flex items-center gap-1.5 rounded-xl border border-[var(--border)] bg-[var(--surface-solid)] px-2.5 py-1 text-xs text-[var(--text-muted)]">
            <span>Exam date</span>
            <input
              type="date"
              value={examDate}
              onChange={(e) => setExamDate(e.target.value)}
              className="bg-transparent text-xs font-medium text-[var(--text)] focus:outline-none"
              aria-label="Target exam date (optional)"
            />
          </label>
          <label className="inline-flex items-center gap-1.5 rounded-xl border border-[var(--border)] bg-[var(--surface-solid)] px-2.5 py-1 text-xs text-[var(--text-muted)]">
            <span>Memory goal</span>
            <select
              value={targetRecall}
              onChange={(e) => setTargetRecall(Number(e.target.value))}
              className="bg-transparent font-semibold text-[var(--text)] focus:outline-none"
              aria-label="Target recall probability"
            >
              <option value={0.7}>70%</option>
              <option value={0.75}>75%</option>
              <option value={0.8}>80%</option>
              <option value={0.85}>85%</option>
            </select>
          </label>
          <Button variant="secondary" size="sm" loading={regenerating} onClick={handleRegenerate}>
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Regenerate plan
          </Button>
          <Tabs
            items={VIEW_TABS}
            activeId={view}
            onChange={setView}
            layoutId="planner-view-pill"
            size="sm"
          />
        </div>
      </header>

      <Card tone="ai" spotlight={false} className="p-5">
        <button type="button" aria-expanded={showTips} onClick={() => setShowTips(!showTips)}
          className="flex w-full items-center justify-between gap-3 text-left text-sm font-semibold text-[var(--text)]">
          <span>Practice ideas from Flora</span>
          <span className="text-[var(--accent-cyan)]">{showTips ? 'Hide' : 'Show'}</span>
        </button>
        {showTips && <TopicSuggestions />}
      </Card>

      {loading ? (
        <div className="space-y-3">
          <SkeletonCard rows={2} />
          <SkeletonCard rows={2} />
          <SkeletonCard rows={2} />
        </div>
      ) : null}

      {!loading && error ? (
        <ErrorState title="Could not load revision plan" message={error} onRetry={retry} />
      ) : null}

      {!loading && !error && items.length === 0 ? (
        <EmptyState
          icon={CheckCircle2}
          title="All caught up!"
          description="You have completed every scheduled revision in your current queue. Browse topics to practice something new."
          actionLabel="Browse topics"
          onAction={() => navigate('/topics')}
        />
      ) : null}

      {!loading && !error && items.length > 0 ? (
        <AnimatePresence mode="wait">
          {view === 'list' ? (
            <motion.div
              key="list-view"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              className="space-y-3"
            >
              <AnimatePresence>
                {items.map((item) => (
                  <PlannerItemRow
                    key={item.id}
                    item={item}
                    completing={completingId === item.id}
                    onStart={(topicId, lvl) =>
                      navigate(`/topics/${encodeURIComponent(topicId)}?level=${encodeURIComponent(lvl || 'beginner')}`)
                    }
                    onDone={handleDone}
                  />
                ))}
              </AnimatePresence>
            </motion.div>
          ) : (
            <motion.div
              key="week-view"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4"
            >
              {groupedByDate.map(([date, dayItems]) => (
                <Card key={date} spotlight={false} className="p-4 space-y-3">
                  <div className="flex items-center justify-between border-b border-[var(--border)] pb-2.5">
                    <h2 className="text-sm font-semibold text-[var(--text)]">
                      {formatDueLabel(date)}
                    </h2>
                    <Badge tone="neutral">{dayItems.length} item{dayItems.length > 1 ? 's' : ''}</Badge>
                  </div>
                  <AnimatePresence>
                    <div className="space-y-2.5">
                      {dayItems.map((item) => (
                        <motion.div
                          key={item.id}
                          layout
                          exit={{ opacity: 0, scale: 0.94 }}
                          className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/70 p-3 space-y-2.5"
                        >
                          <div className="flex items-start justify-between gap-2">
                            <p className="text-sm font-medium text-[var(--text)] leading-snug">
                              {item.topic_name}
                            </p>
                            <div className="flex items-center gap-1 shrink-0">
                              {item.level ? <LevelBadge level={item.level} short /> : null}
                              <RiskBadge risk={item.risk} compact />
                            </div>
                          </div>
                          <div className="flex items-center justify-between text-xs text-[var(--text-muted)]">
                            <span className="tabular-nums">{item.minutes} min</span>
                            <span>{item.priority}</span>
                          </div>
                          <div className="flex items-center gap-2 pt-1">
                            <Button
                              variant="secondary"
                              size="sm"
                              className="flex-1"
                              onClick={() =>
                                navigate(`/quiz/${encodeURIComponent(item.topic_id)}?level=${encodeURIComponent(item.level || 'beginner')}`)
                              }
                            >
                              <Play className="h-3.5 w-3.5" aria-hidden="true" />
                              Start
                            </Button>
                            <Button
                              variant="primary"
                              size="sm"
                              className="flex-1"
                              loading={completingId === item.id}
                              onClick={() => handleDone(item.id)}
                            >
                              {completingId !== item.id ? (
                                <Check className="h-3.5 w-3.5" aria-hidden="true" />
                              ) : null}
                              Done
                            </Button>
                          </div>
                        </motion.div>
                      ))}
                    </div>
                  </AnimatePresence>
                </Card>
              ))}
            </motion.div>
          )}
        </AnimatePresence>
      ) : null}
    </PageTransition>
  )
}
