import { useMemo, useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ArrowLeft, BookOpen, Briefcase, Play, Sparkles } from 'lucide-react'
import { getLevelMeta, getRecommendedLevelFromState, LEVEL_ORDER, LEVELS } from '../config/levels'
import { useToast } from '../context/ToastContext'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import { LevelSelector } from '../components/features/topics/LevelSelector'
import { PracticeChallenges } from '../components/features/topics/PracticeChallenges'
import { RealWorldSection } from '../components/features/topics/RealWorldSection'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { CodeBlock } from '../components/ui/CodeBlock'
import { ErrorState } from '../components/ui/ErrorState'
import { LevelBadge } from '../components/ui/LevelBadge'
import { Modal } from '../components/ui/Modal'
import { PageTransition } from '../components/ui/PageTransition'
import { PageSkeleton } from '../components/ui/Skeleton'
import { SourceBadge } from '../components/ui/SourceBadge'
import { Tabs } from '../components/ui/Tabs'
import { Card } from '../components/ui/Card'

export default function TopicDetailPage() {
  const { topicId } = useParams()
  const [searchParams, setSearchParams] = useSearchParams()
  const navigate = useNavigate()
  const { pushToast } = useToast()

  const { data, setData, error, loading, retry } = useAsync(
    () => api.getTopicDetail(topicId),
    [topicId]
  )

  const [questionCount, setQuestionCount] = useState('6')
  const quizSource = 'ai'

  const levels = useMemo(() => data?.levels || [], [data])
  const recommended = useMemo(() => getRecommendedLevelFromState(levels), [levels])

  const queryLevel = searchParams.get('level')
  const selectedLevel =
    queryLevel && LEVELS[queryLevel] ? queryLevel : recommended.level || 'beginner'

  const handleSelectLevel = (lvl) => {
    setSearchParams({ level: lvl }, { replace: true })
  }

  const handleStartQuiz = (lvl, isPlacement = false) => {
    const params = new URLSearchParams({ level: lvl, count: questionCount, source: quizSource })
    if (isPlacement) params.set('placement', '1')
    navigate(`/quiz/${encodeURIComponent(topicId)}?${params.toString()}`)
  }

  const handleToggleChallenge = async (challengeId, completed) => {
    try {
      const res = await api.completeChallenge(challengeId, topicId, completed)
      setData((prev) => {
        if (!prev) return prev
        const nextChallenges = { ...prev.challenges }
        for (const lvl of LEVEL_ORDER) {
          nextChallenges[lvl] = (nextChallenges[lvl] || []).map((c) =>
            c.id === challengeId ? { ...c, completed } : c
          )
        }
        return {
          ...prev,
          challenges: nextChallenges,
          practice_progress: res.practice_progress || prev.practice_progress,
        }
      })
      if (completed) {
        pushToast({
          title: 'Practice challenge marked complete',
          description: 'Self-reported progress updated separately from quiz accuracy.',
          variant: 'success',
        })
      }
    } catch (err) {
      pushToast({
        title: 'Could not update challenge',
        description: err?.message || 'Please try again.',
        variant: 'error',
      })
    }
  }

  const topic = data?.topic
  const levelChallenges = data?.challenges?.[selectedLevel] || []
  const levelPracticeProgress = data?.practice_progress?.by_level?.[selectedLevel] || {
    completed: 0,
    total: levelChallenges.length,
  }

  return (
    <PageTransition className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Button variant="ghost" size="sm" onClick={() => navigate('/topics')}>
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to topics
        </Button>
        {topic ? (
          <Button
            variant="secondary"
            size="sm"
            onClick={() =>
              navigate(`/tutor?topic=${encodeURIComponent(topicId)}&level=${selectedLevel}`)
            }
          >
            <Sparkles className="h-4 w-4 text-[var(--accent-violet)]" aria-hidden="true" />
            Ask AI Tutor ({getLevelMeta(selectedLevel).label})
          </Button>
        ) : null}
      </div>

      {loading ? <PageSkeleton /> : null}
      {!loading && error ? (
        <ErrorState title="Could not load topic details" message={error} onRetry={retry} />
      ) : null}

      {!loading && !error && topic ? (
        <>
          <header className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="neutral">{topic.subject}</Badge>
              <LevelBadge level={selectedLevel} />
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[var(--text)]">
              {topic.name}
            </h1>
            <p className="text-sm text-[var(--text-muted)] max-w-2xl">{topic.description}</p>
            {topic.where_used ? (
              <div className="inline-flex items-start sm:items-center gap-2 rounded-xl border border-[var(--accent-cyan)]/25 bg-[var(--accent-cyan-soft)] px-3.5 py-2 text-xs text-[var(--text)]">
                <Briefcase className="h-4 w-4 text-[var(--accent-cyan)] shrink-0 mt-0.5 sm:mt-0" aria-hidden="true" />
                <span>
                  <strong className="text-[var(--accent-cyan)]">Where you will use this:</strong>{' '}
                  {topic.where_used}
                </span>
              </div>
            ) : null}
          </header>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-3">
              <span className="text-xs font-medium text-[var(--text-muted)]">Quiz mode:</span>
              <SourceBadge source="ai" />
              <span className="text-xs text-[var(--text-muted)]">
                Mixed-type AI questions for {getLevelMeta(selectedLevel).label} level
              </span>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-medium text-[var(--text-muted)]">Questions:</span>
              <Tabs
                items={[
                  { id: '6', label: '6 questions' },
                  { id: '10', label: '10 questions' },
                ]}
                activeId={questionCount}
                onChange={setQuestionCount}
                layoutId="quiz-count-toggle"
                size="sm"
              />
            </div>
          </div>

          <LevelSelector
            levels={levels}
            selectedLevel={selectedLevel}
            recommended={recommended}
            questionCount={questionCount}
            onSelect={handleSelectLevel}
            onStartQuiz={(lvl) => handleStartQuiz(lvl, false)}
          />

          <RealWorldSection items={data.real_world || []} />

          {(data.materials_by_level?.[selectedLevel] || data.materials)?.length ? (
            <section className="space-y-4">
              <div className="flex flex-wrap items-center gap-2">
                <BookOpen className="h-4 w-4 text-[var(--accent-cyan)]" aria-hidden="true" />
                <h2 className="text-lg font-semibold text-[var(--text)]">Study Materials</h2>
                <LevelBadge level={selectedLevel} />
              </div>
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                {(data.materials_by_level?.[selectedLevel] || data.materials).map((m) => (
                  <Card key={m.title} spotlight={false} className="p-5 space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="text-sm font-semibold text-[var(--text)]">{m.title}</h3>
                      <Badge tone="neutral">{m.kind}</Badge>
                    </div>
                    <p className="text-xs text-[var(--text-muted)] leading-relaxed">{m.summary}</p>
                    {m.key_points?.length ? (
                      <ul className="space-y-1 text-xs text-[var(--text)] list-disc pl-4">
                        {m.key_points.map((pt) => (
                          <li key={pt}>{pt}</li>
                        ))}
                      </ul>
                    ) : null}
                    {m.code_example ? (
                      <CodeBlock
                        code={m.code_example}
                        language={m.language || 'python'}
                        title={`Example (${m.language || 'python'})`}
                      />
                    ) : null}
                  </Card>
                ))}
              </div>
            </section>
          ) : null}

          <PracticeChallenges
            level={selectedLevel}
            challenges={levelChallenges}
            progress={levelPracticeProgress}
            onToggleComplete={handleToggleChallenge}
          />
        </>
      ) : null}
    </PageTransition>
  )
}
