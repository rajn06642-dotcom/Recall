import { Companion } from '../components/Companion'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { BookOpen, Clock, Sparkles } from 'lucide-react'
import { useAuth } from '../context/useAuth'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import { formatTodayHeading } from '../utils/format'
import { AccuracyTrendChart } from '../components/charts/AccuracyTrendChart'
import { MasteryMatrix } from '../components/features/dashboard/MasteryMatrix'
import { StatCardsGrid } from '../components/features/dashboard/StatCardsGrid'
import { StudyLoggerModal } from '../components/features/dashboard/StudyLoggerModal'
import { WeakAndUpcomingPanels } from '../components/features/dashboard/WeakAndUpcomingPanels'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { PageTransition } from '../components/ui/PageTransition'
import { PageSkeleton } from '../components/ui/Skeleton'

export default function DashboardPage() {
  const { student } = useAuth()
  const navigate = useNavigate()
  const studentId = student?.id || 'demo-student-01'
  const [levelFilter, setLevelFilter] = useState('all')
  const [loggerOpen, setLoggerOpen] = useState(false)

  const { data, error, loading, retry } = useAsync(
    async () => {
      const [dashboard, plan, profile] = await Promise.all([
        api.getDashboard(studentId),
        api.getPlan(studentId),
        api.getProfile(studentId).catch(() => null),
      ])
      return { dashboard, plan, profile }
    },
    [studentId]
  )

  const next = [...(data?.plan?.items || [])].sort((a, b) => a.due_date.localeCompare(b.due_date))[0]
  const firstName = student?.name?.trim() || 'Student'

  return (
    <PageTransition className="space-y-8">
      <header className="study-banner">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-[var(--accent-cyan)]">
            {formatTodayHeading()}
          </p>
          <h1 className="mt-1 text-2xl sm:text-3xl font-bold tracking-tight text-[var(--text)]">
            Welcome back, {firstName}
          </h1>
          <p className="mt-1 text-sm text-[var(--text-muted)]">
            {next ? <>Next review &middot; <strong>{next.topic_name}</strong> &middot; {next.minutes} min</> : 'Choose a topic or log a study session.'}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <Button variant="secondary" size="sm" onClick={() => setLoggerOpen(true)}>
            <Clock className="h-4 w-4 text-[var(--accent-cyan)]" aria-hidden="true" />
            Log study session
          </Button>
          <Button variant="secondary" size="sm" onClick={() => navigate('/tutor')}>
            <Sparkles className="h-4 w-4 text-[var(--accent-violet)]" aria-hidden="true" />
            Open AI Tutor
          </Button>
          <Button size="sm" onClick={() => navigate(next ? '/planner' : '/topics')}>
            <BookOpen className="h-4 w-4" aria-hidden="true" />
            {next ? "Open planner" : "Browse topics"}
          </Button>
        </div>
        <Companion compact />
      </header>

      {loading ? <PageSkeleton /> : null}

      {!loading && error ? (
        <ErrorState
          title="Could not load your dashboard"
          message={error}
          onRetry={retry}
        />
      ) : null}

      {!loading && !error && (!data?.dashboard || (data.dashboard.total_attempts ?? 0) === 0) ? (
        <EmptyState
          title="No learning history yet"
          description="Take your first topic quiz or log a study session to unlock your study streak, forgetting-risk predictions, and personalized revision schedule."
          actionLabel="Browse topics"
          onAction={() => navigate('/topics')}
        />
      ) : null}

      {!loading && !error && data?.dashboard && (data.dashboard.total_attempts ?? 0) > 0 ? (
        <>
          <StatCardsGrid dashboard={data.dashboard} activeLevel={levelFilter} />

          {data.profile ? (
            <Card tone="analytic" spotlight={false} className="p-4 sm:p-5">
              <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
                <h2 className="text-sm font-semibold text-[var(--text)]">Learner Profile &amp; Consistency</h2>
                <Badge tone="neutral">Personalization: {Math.round((data.profile.personalization_strength ?? 0) * 100)}%</Badge>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/60 p-3">
                  <p className="text-[var(--text-muted)]">Est. Stability</p>
                  <p className="mt-1 text-base font-bold tabular-nums text-[var(--text)]">
                    {data.profile.estimated_memory_stability ?? '—'}d
                  </p>
                </div>
                <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/60 p-3">
                  <p className="text-[var(--text-muted)]">Review Consistency</p>
                  <p className="mt-1 text-base font-bold tabular-nums text-[var(--text)]">
                    {Math.round((data.profile.learning_consistency ?? 0) * 100)}%
                  </p>
                </div>
                <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/60 p-3">
                  <p className="text-[var(--text-muted)]">Recent Accuracy</p>
                  <p className="mt-1 text-base font-bold tabular-nums text-[var(--text)]">
                    {Math.round(data.profile.recent_retrieval_accuracy ?? 0)}%
                  </p>
                </div>
                <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/60 p-3">
                  <p className="text-[var(--text-muted)]">Plan Completion</p>
                  <p className="mt-1 text-base font-bold tabular-nums text-[var(--text)]">
                    {Math.round((data.profile.review_completion_rate ?? 1) * 100)}%
                  </p>
                </div>
              </div>
            </Card>
          ) : null}

          <MasteryMatrix
            matrix={data.dashboard.mastery_matrix || []}
            levelFilter={levelFilter}
            onFilterChange={setLevelFilter}
          />

          <Card tone="analytic" className="p-5 sm:p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-[var(--text)]">Accuracy over time</h2>
                <p className="text-xs text-[var(--text-muted)]">
                  Recent quiz accuracy trajectory across topics and levels
                </p>
              </div>
              <Badge tone="neutral">Last {data.dashboard.accuracy_trend?.length || 0} sessions</Badge>
            </div>
            <AccuracyTrendChart data={data.dashboard.accuracy_trend || []} />
          </Card>

          <WeakAndUpcomingPanels
            topics={data.dashboard.topics || []}
            planItems={data.plan?.items || []}
          />

          <Card tone="ai" spotlight={false} className="p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <Badge tone="violet">AI generated</Badge>
                <span className="text-xs text-[var(--text-muted)]">Latest revision plan</span>
              </div>
              <p className="text-sm font-medium text-[var(--text)]">
                Need a focused day-by-day study plan? Generate a validated recommendation based on your current forgetting risk.
              </p>
            </div>
            <Button variant="ai" size="sm" onClick={() => navigate('/recommendations')} className="shrink-0">
              <Sparkles className="h-4 w-4" aria-hidden="true" />
              Open AI Plans
            </Button>
          </Card>
        </>
      ) : null}

      <StudyLoggerModal
        open={loggerOpen}
        onClose={() => setLoggerOpen(false)}
        topics={(data?.dashboard?.topics || []).map((t) => ({ topic_id: t.topic_id, name: t.name }))}
        onLogged={retry}
      />
    </PageTransition>
  )
}
