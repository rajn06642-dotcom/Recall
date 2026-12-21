import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ChevronDown, ChevronUp, ExternalLink, History, RotateCcw } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import { formatShortDate } from '../utils/format'
import { ReviewAccordion } from '../components/features/results/ReviewAccordion'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { LevelBadge } from '../components/ui/LevelBadge'
import { PageTransition } from '../components/ui/PageTransition'
import { PageSkeleton } from '../components/ui/Skeleton'

export default function HistoryPage() {
  const { student } = useAuth()
  const navigate = useNavigate()
  const studentId = student?.id || 'demo-student-01'
  const [expandedId, setExpandedId] = useState(null)

  const { data, error, loading, retry } = useAsync(
    () => api.getAttemptHistory(studentId),
    [studentId]
  )
  const attempts = data?.attempts || []

  return (
    <PageTransition className="max-w-4xl mx-auto space-y-6">
      <header className="space-y-1">
        <Badge tone="cyan" icon={History}>
          Quiz History
        </Badge>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[var(--text)]">
          Past Quizzes &amp; Answers
        </h1>
        <p className="text-sm text-[var(--text-muted)]">
          Review every quiz you have taken so far, including your selected answers, correct answers, and explanations.
        </p>
      </header>

      {loading ? <PageSkeleton /> : null}
      {!loading && error ? (
        <ErrorState title="Could not load quiz history" message={error} onRetry={retry} />
      ) : null}

      {!loading && !error && attempts.length === 0 ? (
        <EmptyState
          title="No quiz history yet"
          description="Complete your first AI quiz to see all questions, your answers, and explanations saved here."
          actionLabel="Browse topics"
          onAction={() => navigate('/topics')}
        />
      ) : null}

      {!loading && !error && attempts.length > 0 ? (
        <div className="space-y-4">
          {attempts.map((att) => {
            const isOpen = expandedId === att.attempt_id
            const scoreTone =
              att.accuracy >= 70 ? 'success' : att.accuracy >= 50 ? 'warning' : 'danger'
            return (
              <Card key={att.attempt_id} spotlight={false} className="p-5 space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-base font-semibold text-[var(--text)]">
                        {att.topic_name}
                      </h2>
                      <LevelBadge level={att.level} />
                      <Badge tone={scoreTone}>
                        {att.accuracy}% ({att.correct_answers}/{att.total_questions})
                      </Badge>
                    </div>
                    <p className="text-xs text-[var(--text-muted)]">
                      Completed {formatShortDate(att.created_at)}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() =>
                        setExpandedId((prev) => (prev === att.attempt_id ? null : att.attempt_id))
                      }
                    >
                      {isOpen ? (
                        <>
                          <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
                          Hide Q&amp;A
                        </>
                      ) : (
                        <>
                          <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                          View Q&amp;A ({att.review?.length || 0})
                        </>
                      )}
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => navigate(`/results/${encodeURIComponent(att.attempt_id)}`)}
                    >
                      <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                      Full report
                    </Button>
                    <Button
                      size="sm"
                      onClick={() =>
                        navigate(
                          `/quiz/${encodeURIComponent(att.topic_id)}?level=${encodeURIComponent(att.level || 'beginner')}&source=ai`
                        )
                      }
                    >
                      <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                      Retake
                    </Button>
                  </div>
                </div>

                {isOpen && att.review?.length ? (
                  <div className="pt-3 border-t border-[var(--border)]">
                    <ReviewAccordion review={att.review} />
                  </div>
                ) : null}
              </Card>
            )
          })}
        </div>
      ) : null}
    </PageTransition>
  )
}
