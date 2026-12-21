import { useState } from 'react'
import { Clock, FlaskConical, RefreshCw } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import { Badge, RiskBadge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { ErrorState } from '../components/ui/ErrorState'
import { PageTransition } from '../components/ui/PageTransition'
import { PageSkeleton } from '../components/ui/Skeleton'

export default function DemoControlsPage() {
  const { student } = useAuth()
  const { pushToast } = useToast()
  const studentId = student?.id || 'demo-student-01'
  const [busy, setBusy] = useState(false)

  const { data, error, loading, retry } = useAsync(async () => {
    const [status, dash] = await Promise.all([
      api.getDemoStatus(),
      api.getDashboard(studentId),
    ])
    return { status, dash }
  }, [studentId])

  const advance = async (days) => {
    setBusy(true)
    try {
      const res = await api.advanceDemoDays(days)
      pushToast({ title: `Clock advanced +${days}d`, description: `Offset now +${res.offset_days} days.`, variant: 'info' })
      retry()
    } catch (err) {
      pushToast({ title: 'Demo action failed', description: err?.message || 'Try again.', variant: 'error' })
    } finally {
      setBusy(false)
    }
  }

  const reseed = async () => {
    setBusy(true)
    try {
      await api.seedDemoStudent()
      pushToast({ title: 'Demo student re-seeded', description: 'Baseline history restored.', variant: 'success' })
      retry()
    } catch (err) {
      pushToast({ title: 'Seed failed', description: err?.message || 'Try again.', variant: 'error' })
    } finally {
      setBusy(false)
    }
  }

  return (
    <PageTransition className="max-w-4xl mx-auto space-y-6">
      <div className="rounded-2xl border border-[var(--warning)]/40 bg-[var(--warning-soft)] p-4 flex items-center gap-3 text-sm">
        <FlaskConical className="h-5 w-5 text-[var(--warning)] shrink-0" aria-hidden="true" />
        <p className="text-[var(--text)]">
          <strong>Demo mode active.</strong> Time-travel controls shift the clock offset strictly for live demonstrations and are disabled when <code>DEMO_MODE=false</code>.
        </p>
      </div>

      <header className="space-y-1">
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[var(--text)]">Demo Controls</h1>
        <p className="text-sm text-[var(--text-muted)]">Advance simulated time to observe forgetting-curve decay and next-review shifts immediately.</p>
      </header>

      {loading ? <PageSkeleton /> : null}
      {!loading && error ? <ErrorState title="Demo controls unavailable" message={error} onRetry={retry} /> : null}

      {!loading && !error && data ? (
        <>
          <Card className="p-5 sm:p-6 flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <p className="text-xs text-[var(--text-muted)] uppercase tracking-wider">Simulated clock offset</p>
              <p className="text-3xl font-bold tabular-nums text-[var(--warning)]">+{data.status.offset_days} days</p>
              <p className="text-xs text-[var(--text-muted)]">{data.status.current_time?.slice(0, 19).replace('T', ' ')}</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" size="sm" loading={busy} onClick={() => advance(1)}><Clock className="h-4 w-4" aria-hidden="true" />+1 day</Button>
              <Button variant="secondary" size="sm" loading={busy} onClick={() => advance(3)}><Clock className="h-4 w-4" aria-hidden="true" />+3 days</Button>
              <Button variant="secondary" size="sm" loading={busy} onClick={() => advance(7)}><Clock className="h-4 w-4" aria-hidden="true" />+7 days</Button>
              <Button size="sm" loading={busy} onClick={reseed}><RefreshCw className="h-4 w-4" aria-hidden="true" />Seed demo student</Button>
            </div>
          </Card>

          <Card tone="analytic" className="p-5 sm:p-6 space-y-3">
            <h2 className="text-base font-semibold text-[var(--text)]">Live retention strip</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              {(data.dash.topics || []).map((t) => (
                <div key={t.topic_id} className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/70 p-3 space-y-2">
                  <p className="text-xs font-semibold text-[var(--text)] truncate">{t.name}</p>
                  <div className="flex items-center justify-between">
                    <span className="text-lg font-bold tabular-nums text-[var(--accent-cyan)]">{t.retention_estimate}%</span>
                    <RiskBadge risk={t.risk} compact />
                  </div>
                  <Badge tone="neutral">{t.days_since_revision}d since revision</Badge>
                </div>
              ))}
            </div>
          </Card>
        </>
      ) : null}
    </PageTransition>
  )
}
