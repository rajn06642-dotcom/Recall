import { useMemo } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Info, Play, Sparkles } from 'lucide-react'
import { LEVEL_ORDER, LEVELS } from '../config/levels'
import { useAuth } from '../context/useAuth'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import { FeatureImportanceBars } from '../components/charts/FeatureImportanceBars'
import { ForgettingCurveChart } from '../components/charts/ForgettingCurveChart'
import { ForgettingSimulatorCard } from '../components/charts/ForgettingSimulatorCard'
import { Badge, RiskBadge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { ErrorState } from '../components/ui/ErrorState'
import { Gauge } from '../components/ui/Gauge'
import { LevelBadge } from '../components/ui/LevelBadge'
import { PageTransition } from '../components/ui/PageTransition'
import { SkeletonCard } from '../components/ui/Skeleton'
import { SourceBadge } from '../components/ui/SourceBadge'
import { Tabs } from '../components/ui/Tabs'

const LEVEL_TABS = LEVEL_ORDER.map((id) => ({ id, label: LEVELS[id].label }))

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

  const tabItems = useMemo(
    () => topics.map((t) => ({ id: t.topic_id, label: t.name })),
    [topics]
  )

  const selectedTopic = topics.find((t) => t.topic_id === selectedTopicId)
  const prediction = predictionState.data

  const setSelection = (topicId, level) => {
    setSearchParams({ topic: topicId, level }, { replace: true })
  }

  return (
    <PageTransition className="space-y-6">
      <header className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <Badge tone="cyan" className="mb-2">
            ML analytic view
          </Badge>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[var(--text)]">
            Retention Analysis
          </h1>
          <p className="mt-1 text-sm text-[var(--text-muted)]">
            Compare heuristic forgetting curves against the ML risk estimate per topic and level.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() =>
              navigate(`/tutor?topic=${encodeURIComponent(selectedTopicId)}&level=${selectedLevel}`)
            }
          >
            <Sparkles className="h-4 w-4 text-[var(--accent-violet)]" aria-hidden="true" />
            Ask AI Tutor
          </Button>
          <Button
            size="sm"
            onClick={() =>
              navigate(`/quiz/${encodeURIComponent(selectedTopicId)}?level=${selectedLevel}`)
            }
          >
            <Play className="h-4 w-4" aria-hidden="true" />
            Take {LEVELS[selectedLevel].label} quiz
          </Button>
        </div>
      </header>

      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        {tabItems.length > 0 ? (
          <div className="overflow-x-auto pb-1">
            <Tabs
              items={tabItems}
              activeId={selectedTopicId}
              onChange={(id) => setSelection(id, selectedLevel)}
              layoutId="retention-topic-tabs"
              size="sm"
            />
          </div>
        ) : null}

        <Tabs
          items={LEVEL_TABS}
          activeId={selectedLevel}
          onChange={(lvl) => setSelection(selectedTopicId, lvl)}
          layoutId="retention-level-tabs"
          size="sm"
        />
      </div>

      {predictionState.loading ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <SkeletonCard rows={7} className="lg:col-span-2" />
          <SkeletonCard rows={7} />
        </div>
      ) : null}

      {!predictionState.loading && predictionState.error ? (
        <ErrorState
          title="Could not load retention prediction"
          message={predictionState.error}
          onRetry={predictionState.retry}
        />
      ) : null}

      {!predictionState.loading && !predictionState.error && prediction ? (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <Card tone="analytic" className="lg:col-span-2 p-5 sm:p-6 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-base font-semibold text-[var(--text)]">
                      {selectedTopic?.name || 'Selected topic'}
                    </h2>
                    <LevelBadge level={selectedLevel} />
                  </div>
                  <p className="text-xs text-[var(--text-muted)] mt-1">
                    {prediction.evidence_quality === 'insufficient'
                      ? 'Complete your first review to personalize this estimate.'
                      : 'Estimated recall over 30 days after your last review.'}
                  </p>
                </div>
                <RiskBadge risk={prediction.risk} />
              </div>
              <ForgettingCurveChart
                curve={prediction.curve || []}
                todayDay={prediction.today_day ?? 0}
                nextReviewDay={prediction.next_review_day}
                targetPct={70}
              />
            </Card>

            <Card tone="analytic" className="p-5 sm:p-6 flex flex-col justify-between gap-6">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-base font-semibold text-[var(--text)]">Risk gauge</h2>
                <Badge tone="neutral">Est. today</Badge>
              </div>
              <Gauge
                probability={prediction.probability}
                risk={prediction.risk}
                label="Predicted probability of forgetting"
              />
              <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/70 p-3.5 text-center space-y-1">
                <p className="text-xs text-[var(--text-muted)]">Current retention estimate</p>
                <p className="text-xl font-bold tabular-nums text-[var(--accent-cyan)]">
                  {prediction.retention_estimate}%
                </p>
                <div className="flex flex-wrap items-center justify-center gap-1.5 pt-1 text-[10px] text-[var(--text-muted)]">
                  {prediction.risk_source ? <SourceBadge source={prediction.risk_source} /> : null}
                  {prediction.evidence_quality ? <Badge tone="neutral">Evidence: {prediction.evidence_quality}</Badge> : null}
                  {prediction.stability_days ? <Badge tone="neutral">S = {prediction.stability_days}d</Badge> : null}
                  {prediction.next_review_at ? <Badge tone="cyan">Next: {prediction.next_review_at}</Badge> : null}
                </div>
                {prediction.ml_weight != null ? (
                  <p className="text-[11px] text-[var(--text-muted)] pt-1">
                    Blend weights: {Math.round((prediction.formula_weight ?? 1) * 100)}% formula / {Math.round((prediction.ml_weight ?? 0) * 100)}% ML
                  </p>
                ) : null}
              </div>
            </Card>
          </div>

          <Card tone="analytic" className="p-5 sm:p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-[var(--text)]">Why is this risky?</h2>
                <p className="text-xs text-[var(--text-muted)]">
                  Evidence from your learning history for {LEVELS[selectedLevel].label} level
                </p>
              </div>
              <SourceBadge source={prediction.risk_source} />
            </div>
            {prediction.explanation_factors?.length ? (
              <ul className="space-y-1.5 rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/60 p-3.5 text-xs text-[var(--text)]">
                {prediction.explanation_factors.map((reason) => (
                  <li key={reason} className="flex items-start gap-2">
                    <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-[var(--accent-cyan)] shrink-0" />
                    <span>{reason}</span>
                  </li>
                ))}
              </ul>
            ) : null}
            {prediction.ml_weight > 0 && prediction.feature_importance?.length > 0 && (
              <FeatureImportanceBars features={prediction.feature_importance} />
            )}
          </Card>

          <Card spotlight={false} className="p-5 space-y-2">
            <h2 className="text-sm font-semibold text-[var(--text)]">How spaced repetition sets your next review date</h2>
            <p className="text-xs text-[var(--text-muted)] leading-relaxed">
              {prediction.evidence_quality === 'insufficient'
                ? 'The initial 50% estimate is a starting point until you review this topic.'
                : <>The formula starts at your estimated recall after review and decays with a stability of{' '}
                    <strong>{prediction.stability_days} days</strong>. The review is due when predicted recall
                    reaches 70% or lower.</>}
              {prediction.next_review_at && <> Review date <strong>{prediction.next_review_at}</strong>.</>}
            </p>
          </Card>

          <ForgettingSimulatorCard initialStability={prediction.stability_days ?? 6} />

          <Card spotlight={false} className="p-5 border border-[var(--warning)]/25 bg-[var(--warning-soft)]/50">
            <div className="flex items-start gap-3">
              <Info className="h-5 w-5 text-[var(--warning)] shrink-0 mt-0.5" aria-hidden="true" />
              <div className="space-y-1 text-xs sm:text-sm">
                <p className="font-semibold text-[var(--text)]">Data source &amp; model honesty note</p>
                <p className="text-[var(--text-muted)]">
                  <strong className="text-[var(--text)]">Source:</strong>{' '}
                  {prediction.data_source}
                </p>
                <p className="text-[var(--text-muted)]">
                  Model trained on synthetic and public educational data. Not validated on real students.
                </p>
              </div>
            </div>
          </Card>
        </>
      ) : null}
    </PageTransition>
  )
}
