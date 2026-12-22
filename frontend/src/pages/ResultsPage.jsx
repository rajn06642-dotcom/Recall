import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, RotateCcw, Sparkles } from 'lucide-react'
import { getLevelMeta } from '../config/levels'
import { useToast } from '../context/ToastContext'
import { api } from '../services/api'
import { LevelProgressCard } from '../components/features/results/LevelProgressCard'
import { RecommendationPanel } from '../components/features/ai/RecommendationPanel'
import { ReviewAccordion } from '../components/features/results/ReviewAccordion'
import { RiskComparisonCard } from '../components/features/results/RiskComparisonCard'
import { ScoreRevealCard } from '../components/features/results/ScoreRevealCard'
import { RealWorldCard } from '../components/features/topics/RealWorldCard'
import { Button } from '../components/ui/Button'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { LevelUpModal } from '../components/ui/LevelUpModal'
import { PageTransition } from '../components/ui/PageTransition'
import { PageSkeleton } from '../components/ui/Skeleton'

export default function ResultsPage() {
  const { attemptId } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  const { pushToast } = useToast()
  const stateResult = location.state?.result || null

  const [result, setResult] = useState(stateResult)
  const [loading, setLoading] = useState(!stateResult)
  const [error, setError] = useState(null)
  const [unlockedModalLevel, setUnlockedModalLevel] = useState(() =>
    stateResult?.attempt_id === attemptId && stateResult.unlocked_levels?.length
      ? stateResult.unlocked_levels[0]
      : null
  )
  const unlockToastAttemptRef = useRef(null)

  useEffect(() => {
    let active = true
    if (stateResult && stateResult.attempt_id === attemptId) {
      if (stateResult.unlocked_levels?.length && unlockToastAttemptRef.current !== attemptId) {
        unlockToastAttemptRef.current = attemptId
        const nextLvl = stateResult.unlocked_levels[0]
        pushToast({
          title: `${getLevelMeta(nextLvl).label} unlocked!`,
          description: 'You reached the unlock rule threshold.',
          variant: 'success',
        })
      }
      return undefined
    }
    api
      .getAttempt(attemptId)
      .then((res) => {
        if (!active) return
        setResult(res)
        setError(null)
      })
      .catch((err) => {
        if (!active) return
        setError(err?.message || 'Attempt results are not available.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [attemptId])

  return (
    <PageTransition className="max-w-4xl mx-auto space-y-6">
      {loading ? <PageSkeleton /> : null}

      {!loading && error ? (
        <ErrorState
          title="Results unavailable"
          message={error}
          onRetry={() => navigate('/topics')}
        />
      ) : null}

      {!loading && !error && !result ? (
        <EmptyState
          title="No attempt found"
          description="Start a topic quiz to view your score reveal, explanations, and updated risk prediction."
          actionLabel="Browse topics"
          onAction={() => navigate('/topics')}
        />
      ) : null}

      {!loading && !error && result ? (
        <>
          <ScoreRevealCard result={result} />

          <div className="flex flex-wrap items-center justify-center gap-3">
            <Button
              variant="primary"
              size="lg"
              onClick={() =>
                navigate(`/topics/${encodeURIComponent(result.topic_id || '')}`)
              }
            >
              Back to {result.topic_name || 'topic'} (Levels &amp; Practice)
            </Button>
            <Button
              variant="secondary"
              size="lg"
              onClick={() =>
                navigate(
                  `/quiz/${encodeURIComponent(result.topic_id || '')}?level=${encodeURIComponent(result.level || 'beginner')}&source=ai`
                )
              }
            >
              <RotateCcw className="h-4 w-4" aria-hidden="true" />
              Retake quiz
            </Button>
            <Button
              variant="ai"
              size="lg"
              onClick={() =>
                navigate(
                  `/tutor?topic=${encodeURIComponent(result.topic_id || '')}&level=${encodeURIComponent(result.level || 'beginner')}&context=mistakes&attemptId=${encodeURIComponent(result.attempt_id || '')}`
                )
              }
            >
              <Sparkles className="h-4 w-4" aria-hidden="true" />
              Explain mistakes
            </Button>
            <Button variant="ghost" size="lg" onClick={() => navigate('/')}>
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              Dashboard
            </Button>
          </div>

          <section aria-labelledby="review-heading" className="space-y-4">
            <h2 id="review-heading" className="text-lg font-semibold text-[var(--text)]">
              Answers &amp; Question Review
            </h2>
            <ReviewAccordion review={result.review || []} defaultExpandAll />
          </section>

          <LevelProgressCard
            level={result.level || 'beginner'}
            progress={result.level_progress ?? result.accuracy ?? 0}
            threshold={result.unlock_threshold}
            recommendation={result.next_level_recommendation}
            onGoToLevel={(lvl) =>
              navigate(`/topics/${encodeURIComponent(result.topic_id)}?level=${encodeURIComponent(lvl)}`)
            }
          />

          {result.prediction ? (
            <RiskComparisonCard
              previousPrediction={result.previous_prediction}
              prediction={result.prediction}
            />
          ) : null}

          {result.real_world_highlights?.length ? (
            <section className="space-y-3">
              <h2 className="text-base font-semibold text-[var(--text)]">
                Where you will apply this
              </h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {result.real_world_highlights.map((rw) => (
                  <RealWorldCard key={rw.scenario_title} item={rw} compact />
                ))}
              </div>
            </section>
          ) : null}

          <LevelUpModal
            unlockedLevel={unlockedModalLevel}
            onClose={() => setUnlockedModalLevel(null)}
            onStartNext={(lvl) => {
              setUnlockedModalLevel(null)
              navigate(`/quiz/${encodeURIComponent(result.topic_id)}?level=${lvl}`)
            }}
          />
        </>
      ) : null}
    </PageTransition>
  )
}
