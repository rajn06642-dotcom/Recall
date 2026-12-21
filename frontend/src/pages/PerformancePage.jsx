import { useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useAuth } from '../context/AuthContext'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import { AccuracyTrendChart } from '../components/charts/AccuracyTrendChart'
import { Badge } from '../components/ui/Badge'
import { Card } from '../components/ui/Card'
import { ErrorState } from '../components/ui/ErrorState'
import { PageTransition } from '../components/ui/PageTransition'
import { PageSkeleton } from '../components/ui/Skeleton'
import { Tabs } from '../components/ui/Tabs'

const LEVEL_FILTERS = [
  { id: 'all', label: 'All levels' },
  { id: 'beginner', label: 'Beginner' },
  { id: 'intermediate', label: 'Intermediate' },
  { id: 'hard', label: 'Hard' },
]

export default function PerformancePage() {
  const { student } = useAuth()
  const studentId = student?.id || 'demo-student-01'
  const [levelFilter, setLevelFilter] = useState('all')

  const { data, error, loading, retry } = useAsync(async () => {
    const [dash, sessions] = await Promise.all([
      api.getDashboard(studentId),
      api.getSessions(studentId),
    ])
    return { dash, sessions }
  }, [studentId])

  const matrix = useMemo(() => {
    const raw = data?.dash?.mastery_matrix || []
    return levelFilter === 'all' ? raw : raw.filter((m) => m.level === levelFilter)
  }, [data, levelFilter])

  const accuracyByTopic = useMemo(() => {
    const grouped = {}
    for (const row of matrix) {
      if (row.accuracy === null || row.accuracy === undefined) continue
      if (!grouped[row.topic_name]) grouped[row.topic_name] = { name: row.topic_name.split(' ')[0], sum: 0, n: 0 }
      grouped[row.topic_name].sum += row.accuracy
      grouped[row.topic_name].n += 1
    }
    return Object.values(grouped).map((g) => ({ topic: g.name, accuracy: Math.round(g.sum / g.n) }))
  }, [matrix])

  const studyByTopic = useMemo(() => {
    const byTopic = data?.sessions?.by_topic || {}
    return Object.entries(byTopic).map(([tid, minutes]) => ({ topic: tid.split('-')[0], minutes }))
  }, [data])

  return (
    <PageTransition className="space-y-6">
      <header className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div className="space-y-1">
          <Badge tone="cyan">Computed from API data</Badge>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[var(--text)]">
            Performance Analytics
          </h1>
          <p className="text-sm text-[var(--text-muted)]">
            Accuracy trajectories, topic averages, and study duration aggregated from recorded attempts and sessions.
          </p>
        </div>
        <Tabs items={LEVEL_FILTERS} activeId={levelFilter} onChange={setLevelFilter} layoutId="perf-level-pill" size="sm" />
      </header>

      {loading ? <PageSkeleton /> : null}
      {!loading && error ? <ErrorState title="Could not load performance data" message={error} onRetry={retry} /> : null}

      {!loading && !error && data ? (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <Card tone="analytic" className="p-5">
              <p className="text-xs uppercase tracking-wider text-[var(--text-muted)]">Quiz Attempts</p>
              <p className="mt-2 text-3xl font-bold tabular-nums text-[var(--text)]">{data.dash.total_attempts}</p>
            </Card>
            <Card tone="analytic" className="p-5">
              <p className="text-xs uppercase tracking-wider text-[var(--text-muted)]">Average Accuracy</p>
              <p className="mt-2 text-3xl font-bold tabular-nums text-[var(--success)]">{data.dash.average_accuracy}%</p>
            </Card>
            <Card tone="analytic" className="p-5">
              <p className="text-xs uppercase tracking-wider text-[var(--text-muted)]">Study Minutes Logged</p>
              <p className="mt-2 text-3xl font-bold tabular-nums text-[var(--accent-cyan)]">{data.sessions.total_minutes ?? 0}m</p>
            </Card>
          </div>

          <Card tone="analytic" className="p-5 sm:p-6 space-y-3">
            <h2 className="text-base font-semibold text-[var(--text)]">Attempts &amp; accuracy over time</h2>
            <AccuracyTrendChart data={data.dash.accuracy_trend || []} />
          </Card>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card tone="analytic" className="p-5 sm:p-6 space-y-3">
              <h2 className="text-base font-semibold text-[var(--text)]">Accuracy by topic ({levelFilter})</h2>
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={accuracyByTopic} margin={{ top: 10, right: 12, left: -16, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                    <XAxis dataKey="topic" tick={{ fill: 'var(--text-muted)', fontSize: 11 }} axisLine={false} tickLine={false} />
                    <YAxis domain={[0, 100]} tick={{ fill: 'var(--text-muted)', fontSize: 11 }} axisLine={false} tickLine={false} tickFormatter={(v) => `${v}%`} />
                    <Tooltip />
                    <Bar dataKey="accuracy" fill="var(--accent-cyan)" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card tone="analytic" className="p-5 sm:p-6 space-y-3">
              <h2 className="text-base font-semibold text-[var(--text)]">Study time per topic (min)</h2>
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={studyByTopic} margin={{ top: 10, right: 12, left: -16, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                    <XAxis dataKey="topic" tick={{ fill: 'var(--text-muted)', fontSize: 11 }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fill: 'var(--text-muted)', fontSize: 11 }} axisLine={false} tickLine={false} />
                    <Tooltip />
                    <Bar dataKey="minutes" fill="var(--accent-violet)" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>
        </>
      ) : null}
    </PageTransition>
  )
}
