import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { AlertTriangle, ArrowRight, CheckCircle2, Clock, Lightbulb, Search } from 'lucide-react'
import { LEVEL_ORDER, LEVELS } from '../config/levels'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import { formatShortDate } from '../utils/format'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { ErrorState } from '../components/ui/ErrorState'
import { LevelBadge, MiniLevelChip } from '../components/ui/LevelBadge'
import { PageTransition } from '../components/ui/PageTransition'
import { PageSkeleton } from '../components/ui/Skeleton'
import { Tabs } from '../components/ui/Tabs'
import { Timeline } from '../components/ui/Timeline'
import { SyllabusAnalyzerCard } from '../components/features/ai/SyllabusAnalyzerCard'

export default function WorkspacePage() {
  const { student } = useAuth()
  const { pushToast } = useToast()
  const navigate = useNavigate()
  const studentId = student?.id || 'demo-student-01'

  const [subject, setSubject] = useState('All')
  const [search, setSearch] = useState('')
  const [topicId, setTopicId] = useState('python-fundamentals')
  const [level, setLevel] = useState('beginner')
  const [sessionType, setSessionType] = useState('revision')
  const [duration, setDuration] = useState(20)
  const [notes, setNotes] = useState('')
  const [saving, setSaving] = useState(false)
  const [effectMsg, setEffectMsg] = useState('')

  const { data, error, loading, retry } = useAsync(async () => {
    const [topicsRes, sessionsRes, dashRes] = await Promise.all([
      api.getTopics(),
      api.getSessions(studentId),
      api.getDashboard(studentId),
    ])
    return { topics: topicsRes.topics || [], sessions: sessionsRes, dash: dashRes }
  }, [studentId])

  const topics = useMemo(() => data?.topics || [], [data])
  const subjects = useMemo(() => {
    const uniq = Array.from(new Set(topics.map((t) => t.subject)))
    return [{ id: 'All', label: 'All' }, ...uniq.map((s) => ({ id: s, label: s }))]
  }, [topics])

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    return topics.filter((t) => (subject === 'All' || t.subject === subject) && (!q || t.name.toLowerCase().includes(q) || t.description.toLowerCase().includes(q)))
  }, [topics, subject, search])

  const handleLog = async (e) => {
    e.preventDefault()
    setSaving(true)
    setEffectMsg('')
    try {
      await api.logSession({ topic_id: topicId, level, session_type: sessionType, duration_minutes: Math.max(1, Number(duration) || 15), notes })
      const pred = await api.getPrediction(studentId, topicId, level)
      setEffectMsg(`Updated ${LEVELS[level].label} estimate: ${pred.retention_estimate}% retention · ${pred.risk} risk · next review ${pred.next_review_at || 'soon'}.`)
      setNotes('')
      pushToast({ title: 'Session recorded', description: `${duration} min ${sessionType} event saved.`, variant: 'success' })
      retry()
    } catch (err) {
      pushToast({ title: 'Could not save session', description: err?.message || 'Try again.', variant: 'error' })
    } finally {
      setSaving(false)
    }
  }

  const insights = data?.dash?.behaviour_insights || []
  const timelineItems = (data?.sessions?.sessions || []).slice(0, 6).map((s) => {
    const tName = topics.find((t) => t.topic_id === s.topic_id)?.name || s.topic_id
    return {
      id: s.id,
      title: `${tName} · ${s.session_type}`,
      meta: `${s.duration_minutes} min · ${formatShortDate(s.timestamp)}`,
      description: s.notes || 'Study event recorded.',
      badges: <LevelBadge level={s.level} short />,
    }
  })

  return (
    <PageTransition className="space-y-6">
      <header className="space-y-1">
        <Badge tone="cyan">Objective 2 · Learner behaviour</Badge>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[var(--text)]">
          Learning Workspace
        </h1>
        <p className="text-sm text-[var(--text-muted)]">
          Log study/revision events, inspect behaviour insights, and launch level-aware practice.
        </p>
      </header>

      {loading ? <PageSkeleton /> : null}
      {!loading && error ? <ErrorState title="Could not load workspace" message={error} onRetry={retry} /> : null}

      {!loading && !error ? (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card className="p-5 sm:p-6 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-[var(--text)]">Study Session Logger</h2>
                <Badge tone="neutral" icon={Clock}>
                  Total: {data?.sessions?.total_minutes ?? 0} min
                </Badge>
              </div>
              <form onSubmit={handleLog} className="space-y-3">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label htmlFor="ws-topic" className="block text-xs text-[var(--text-muted)] mb-1">Topic</label>
                    <select id="ws-topic" value={topicId} onChange={(e) => setTopicId(e.target.value)} className="w-full h-10 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] px-3 text-sm text-[var(--text)]">
                      {topics.map((t) => <option key={t.topic_id} value={t.topic_id}>{t.name}</option>)}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="ws-level" className="block text-xs text-[var(--text-muted)] mb-1">Level</label>
                    <select id="ws-level" value={level} onChange={(e) => setLevel(e.target.value)} className="w-full h-10 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] px-3 text-sm text-[var(--text)]">
                      {LEVEL_ORDER.map((lvl) => <option key={lvl} value={lvl}>{LEVELS[lvl].label}</option>)}
                    </select>
                  </div>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label htmlFor="ws-type" className="block text-xs text-[var(--text-muted)] mb-1">Type</label>
                    <select id="ws-type" value={sessionType} onChange={(e) => setSessionType(e.target.value)} className="w-full h-10 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] px-3 text-sm text-[var(--text)]">
                      <option value="revision">Revision</option>
                      <option value="study">Study</option>
                    </select>
                  </div>
                  <div>
                    <label htmlFor="ws-min" className="block text-xs text-[var(--text-muted)] mb-1">Duration (minutes)</label>
                    <input id="ws-min" type="number" min={1} max={300} value={duration} onChange={(e) => setDuration(e.target.value)} className="w-full h-10 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] px-3 text-sm tabular-nums text-[var(--text)]" />
                  </div>
                </div>
                <input type="text" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Optional focus note (e.g., LEFT JOIN vs INNER JOIN)" className="w-full h-10 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] px-3 text-sm text-[var(--text)]" />
                <Button type="submit" loading={saving} className="w-full">
                  <Clock className="h-4 w-4" aria-hidden="true" />
                  Log session &amp; update retention
                </Button>
              </form>
              {effectMsg ? (
                <p className="rounded-xl border border-[var(--accent-cyan)]/30 bg-[var(--accent-cyan-soft)] p-3 text-xs text-[var(--text)]">
                  {effectMsg}
                </p>
              ) : null}
            </Card>

            <Card tone="analytic" className="p-5 sm:p-6 space-y-4">
              <h2 className="text-base font-semibold text-[var(--text)]">Behaviour Insights</h2>
              <p className="text-xs text-[var(--text-muted)]">Rule-based observations derived solely from recorded events and attempts.</p>
              <div className="space-y-2.5">
                {insights.map((ins, i) => {
                  const Icon = ins.kind === 'warning' ? AlertTriangle : ins.kind === 'success' ? CheckCircle2 : Lightbulb
                  const color = ins.kind === 'warning' ? 'var(--warning)' : ins.kind === 'success' ? 'var(--success)' : 'var(--accent-cyan)'
                  return (
                    <div key={i} className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/70 p-3 flex items-start gap-2.5">
                      <Icon className="h-4 w-4 shrink-0 mt-0.5" style={{ color }} aria-hidden="true" />
                      <div className="text-xs space-y-0.5">
                        <p className="font-semibold text-[var(--text)]">{ins.title}</p>
                        <p className="text-[var(--text-muted)]">{ins.detail}</p>
                      </div>
                    </div>
                  )
                })}
              </div>
            </Card>
          </div>

          <section className="space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="relative w-full sm:max-w-xs">
                <Search className="pointer-events-none h-4 w-4 text-[var(--text-muted)] absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
                <input type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Filter workspace topics..." className="w-full h-10 rounded-xl border border-[var(--border)] bg-[var(--surface)] pl-9 pr-3 text-sm text-[var(--text)]" />
              </div>
              <Tabs items={subjects} activeId={subject} onChange={setSubject} layoutId="ws-subject-pill" size="sm" />
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {filtered.map((t) => (
                <Card key={t.topic_id} hoverable onClick={() => navigate(`/topics/${encodeURIComponent(t.topic_id)}`)} className="p-4 flex flex-col justify-between gap-3">
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="text-sm font-semibold text-[var(--text)]">{t.name}</h3>
                      <Badge tone="neutral">{t.subject}</Badge>
                    </div>
                    <p className="text-xs text-[var(--text-muted)] mt-1">{t.description}</p>
                  </div>
                  <div className="flex items-center justify-between gap-2 pt-2 border-t border-[var(--border)]">
                    <div className="flex items-center gap-1.5">
                      {(t.levels || []).map((l) => <MiniLevelChip key={l.level} levelStat={l} />)}
                    </div>
                    <span className="inline-flex items-center gap-1 text-xs font-medium text-[var(--accent-cyan)]">
                      Open <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </span>
                  </div>
                </Card>
              ))}
            </div>
          </section>

          <SyllabusAnalyzerCard />

          <Card className="p-5 sm:p-6 space-y-4">
            <h2 className="text-base font-semibold text-[var(--text)]">Session history timeline</h2>
            {timelineItems.length ? <Timeline items={timelineItems} /> : <p className="text-xs text-[var(--text-muted)]">No sessions logged yet.</p>}
          </Card>
        </>
      ) : null}
    </PageTransition>
  )
}
