import { useState } from 'react'
import { Calendar, Flag, Sparkles, ThumbsUp } from 'lucide-react'
import { useToast } from '../../../context/ToastContext'
import { api } from '../../../services/api'
import { AiGeneratedBadge, Badge, RiskBadge } from '../../ui/Badge'
import { Button } from '../../ui/Button'
import { Card } from '../../ui/Card'
import { LevelBadge } from '../../ui/LevelBadge'

export function RecommendationPanel({ topicId, level = 'beginner' }) {
  const { pushToast } = useToast()
  const [rec, setRec] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [feedbackSent, setFeedbackSent] = useState(false)

  const handleGenerate = async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await api.getRecommendation({ topic_id: topicId, level })
      setRec(data)
    } catch (err) {
      setError(err?.message || 'Could not generate AI recommendation.')
    } finally {
      setLoading(false)
    }
  }

  const handleFeedback = async (rating) => {
    try {
      await api.submitFeedback({
        item_type: 'recommendation',
        item_id: `${topicId}-${level}`,
        rating,
        flag_reason: rating === 'flag' ? 'Needs human review' : '',
      })
      setFeedbackSent(true)
      pushToast({
        title: rating === 'flag' ? 'Feedback flagged' : 'Thanks for the feedback',
        description: 'Recorded for Responsible AI quality monitoring.',
        variant: 'info',
      })
    } catch {
      // Non-blocking
    }
  }

  return (
    <Card tone="ai" spotlight={false} className="p-5 sm:p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <AiGeneratedBadge />
            <LevelBadge level={level} short />
            {rec?.generated_by ? (
              <Badge tone="neutral">
                {typeof rec.generated_by === 'object'
                  ? `${rec.generated_by.provider} · ${rec.generated_by.model}`
                  : rec.generated_by}
              </Badge>
            ) : rec?.provider ? (
              <Badge tone="neutral">Provider: {rec.provider}</Badge>
            ) : null}
          </div>
          <h2 className="text-base font-semibold text-[var(--text)]">
            Personalized AI revision plan
          </h2>
          <p className="text-xs text-[var(--text-muted)]">
            Risk and priority are fixed by the ML/decision engine; AI only writes the study plan.
          </p>
        </div>

        <Button variant="ai" size="sm" loading={loading} onClick={handleGenerate}>
          <Sparkles className="h-4 w-4" aria-hidden="true" />
          {rec ? 'Refresh plan' : 'Generate plan'}
        </Button>
      </div>

      {error ? (
        <p role="alert" className="text-xs text-[var(--danger)]">{error}</p>
      ) : null}

      {rec ? (
        <div className="space-y-4 pt-2 border-t border-[var(--border)]">
          <div className="flex flex-wrap items-center gap-2">
            <RiskBadge risk={rec.risk} compact />
            <Badge tone="warning">Priority: {rec.priority}</Badge>
          </div>
          <p className="text-sm text-[var(--text)] leading-relaxed">{rec.recommendation}</p>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {(rec.revision_plan || []).map((step) => (
              <div
                key={`${step.day}-${step.activity}`}
                className="rounded-xl border border-[var(--accent-violet)]/25 bg-[var(--accent-violet-soft)] p-3 space-y-1"
              >
                <div className="flex items-center justify-between text-xs font-semibold text-[var(--accent-violet)]">
                  <span className="inline-flex items-center gap-1">
                    <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
                    {step.day}
                  </span>
                  <span className="tabular-nums">{step.minutes} min</span>
                </div>
                <p className="text-xs text-[var(--text)] leading-snug">{step.activity}</p>
              </div>
            ))}
          </div>

          {rec.practice_activities?.length ? (
            <ul className="list-disc pl-5 text-xs text-[var(--text-muted)] space-y-1">
              {rec.practice_activities.map((a) => (
                <li key={a}>{a}</li>
              ))}
            </ul>
          ) : null}

          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[var(--border)]">
            <p className="text-[11px] text-[var(--text-muted)] italic">{rec.disclaimer}</p>
            {!feedbackSent ? (
              <div className="flex items-center gap-2">
                <Button variant="ghost" size="sm" onClick={() => handleFeedback('helpful')}>
                  <ThumbsUp className="h-3.5 w-3.5" aria-hidden="true" />
                  Helpful
                </Button>
                <Button variant="ghost" size="sm" onClick={() => handleFeedback('flag')}>
                  <Flag className="h-3.5 w-3.5 text-[var(--warning)]" aria-hidden="true" />
                  Flag
                </Button>
              </div>
            ) : (
              <span className="text-[11px] font-medium text-[var(--success)]">Feedback saved</span>
            )}
          </div>
        </div>
      ) : null}
    </Card>
  )
}
