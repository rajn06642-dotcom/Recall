import { useNavigate } from 'react-router-dom'
import { CalendarClock, Clock, Play, ArrowRight } from 'lucide-react'
import { formatDueLabel } from '../../../utils/format'
import { sortByRisk } from '../../../utils/risk'
import { RiskBadge } from '../../ui/Badge'
import { Button } from '../../ui/Button'
import { Card } from '../../ui/Card'

export function WeakAndUpcomingPanels({ topics = [], planItems = [] }) {
  const navigate = useNavigate()
  const weakTopics = sortByRisk(topics)
    .filter((t) => t.risk === 'high' || t.risk === 'medium')
    .slice(0, 4)
  const upNext = [...planItems]
    .sort((a, b) => a.due_date.localeCompare(b.due_date))
    .slice(0, 3)

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <Card tone="analytic" className="p-5 sm:p-6">
        <div className="flex items-center justify-between gap-2 mb-4">
          <div>
            <h2 className="text-base font-semibold text-[var(--text)]">Weak topics</h2>
            <p className="text-xs text-[var(--text-muted)]">Ranked by predicted forgetting risk</p>
          </div>
          <button
            type="button"
            onClick={() => navigate('/retention')}
            className="text-xs font-medium text-[var(--accent-cyan)] hover:underline inline-flex items-center gap-1 cursor-pointer"
          >
            View analysis
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>

        {weakTopics.length === 0 ? (
          <p className="text-sm text-[var(--text-muted)] py-6 text-center">
            No topics are currently flagged at risk. Keep reviewing!
          </p>
        ) : (
          <ul className="space-y-3">
            {weakTopics.map((topic) => (
              <li
                key={topic.topic_id}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/60 px-4 py-3"
              >
                <div className="min-w-0">
                  <p className="text-sm font-medium text-[var(--text)] truncate">{topic.name}</p>
                  <div className="mt-1.5 flex flex-wrap items-center gap-2">
                    <RiskBadge risk={topic.risk} compact />
                    <span className="text-xs tabular-nums text-[var(--text-muted)]">
                      {Math.round((topic.probability || 0) * 100)}% forgetting risk
                    </span>
                  </div>
                </div>
                <Button
                  size="sm"
                  onClick={() => navigate(`/topics/${encodeURIComponent(topic.topic_id)}`)}
                  className="self-start sm:self-center shrink-0"
                >
                  <Play className="h-3.5 w-3.5" aria-hidden="true" />
                  Revise now
                </Button>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card className="p-5 sm:p-6">
        <div className="flex items-center justify-between gap-2 mb-4">
          <div>
            <h2 className="text-base font-semibold text-[var(--text)]">Up next</h2>
            <p className="text-xs text-[var(--text-muted)]">Next 3 scheduled spaced revisions</p>
          </div>
          <button
            type="button"
            onClick={() => navigate('/planner')}
            className="text-xs font-medium text-[var(--accent-cyan)] hover:underline inline-flex items-center gap-1 cursor-pointer"
          >
            Open planner
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>

        {upNext.length === 0 ? (
          <p className="text-sm text-[var(--text-muted)] py-6 text-center">
            All scheduled revisions are complete!
          </p>
        ) : (
          <ul className="space-y-3">
            {upNext.map((item) => (
              <li
                key={item.id}
                className="flex items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/60 px-4 py-3"
              >
                <div className="min-w-0">
                  <p className="text-sm font-medium text-[var(--text)] truncate">{item.topic_name}</p>
                  <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-[var(--text-muted)]">
                    <span className="inline-flex items-center gap-1">
                      <CalendarClock className="h-3.5 w-3.5" aria-hidden="true" />
                      {formatDueLabel(item.due_date)}
                    </span>
                    <span className="inline-flex items-center gap-1 tabular-nums">
                      <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                      {item.minutes} min
                    </span>
                  </div>
                </div>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() =>
                    navigate(
                      `/topics/${encodeURIComponent(item.topic_id)}?level=${encodeURIComponent(item.level || 'beginner')}`
                    )
                  }
                  className="shrink-0"
                >
                  Start
                </Button>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  )
}
