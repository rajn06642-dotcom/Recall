import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import { ArrowRight, Brain, Briefcase, CheckCircle2, Clock, Keyboard, Play, ShieldAlert } from 'lucide-react'
import { getLevelMeta, LEVELS } from '../config/levels'
import { useAuth } from '../context/useAuth'
import { useToast } from '../context/useToast'
import { useAsync } from '../hooks/useAsync'
import { useKeyboardShortcuts } from '../hooks/useKeyboardShortcuts'
import { api } from '../services/api'
import { slideDirection, springSoft } from '../motion/variants'
import { HintDrawer } from '../components/features/quiz/HintDrawer'
import { QuestionRenderer } from '../components/features/quiz/QuestionRenderer'
import { QuestionTimerRing } from '../components/features/quiz/QuestionTimerRing'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { ErrorState } from '../components/ui/ErrorState'
import { LevelBadge } from '../components/ui/LevelBadge'
import { Modal } from '../components/ui/Modal'
import { PageTransition } from '../components/ui/PageTransition'
import { SourceBadge } from '../components/ui/SourceBadge'

function isQuestionAnswered(question, value) {
  if (!question) return false
  if (question.type === 'multi_select') return Array.isArray(value) && value.length > 0
  if (question.type === 'case_study') {
    if (!value || typeof value !== 'object') return false
    return (question.sub_questions || []).every((s) => Boolean(value[s.id]))
  }
  return Boolean(value)
}

export default function QuizPage() {
  const { topicId } = useParams()
  const [searchParams] = useSearchParams()
  const rawLevel = searchParams.get('level') || 'beginner'
  const level = LEVELS[rawLevel] ? rawLevel : 'beginner'
  const rawCount = Number(searchParams.get('count'))
  const count = rawCount === 10 ? 10 : 6
  const source = 'ai'
  const isPlacement = searchParams.get('placement') === '1'
  return <QuizSession key={`${topicId}:${level}:${count}:${source}:${isPlacement}`} topicId={topicId} level={level} count={count} source={source} isPlacement={isPlacement} />
}

function QuizSession({ topicId, level, count, source, isPlacement }) {
  const navigate = useNavigate()
  const { student } = useAuth()
  const { pushToast } = useToast()
  const prefersReduced = useReducedMotion()
  const levelMeta = getLevelMeta(level)

  const { data: quiz, error, loading, retry } = useAsync(
    () => api.getQuiz(topicId, { level, count, source, placement: isPlacement }),
    [topicId, level, count, source, isPlacement]
  )

  const [currentIndex, setCurrentIndex] = useState(0)
  const [direction, setDirection] = useState(1)
  const [answers, setAnswers] = useState({})
  const [hintsUsed, setHintsUsed] = useState([])
  const [clock, setClock] = useState(null)
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [started, setStarted] = useState(false)
  const responseTimesRef = useRef({})
  const questionStartRef = useRef(0)

  const QUESTION_TIME_LIMIT = 30
  const questions = quiz?.questions || []
  const currentQuestion = questions[currentIndex]
  const currentQuestionId = currentQuestion?.id || null
  const elapsedSeconds = clock?.id === currentQuestionId ? clock.seconds : 0
  const total = questions.length
  const answeredCount = questions.filter((q) => isQuestionAnswered(q, answers[q.id])).length
  const progressPct = total > 0 ? ((currentIndex + 1) / total) * 100 : 0
  const autoSubmittedRef = useRef(false)

  useEffect(() => {
    if (!currentQuestionId || !started) return undefined
    questionStartRef.current = Date.now()
    const startedAt = Date.now()
    const timer = window.setInterval(() => {
      setClock({ id: currentQuestionId, seconds: Math.floor((Date.now() - startedAt) / 1000) })
    }, 500)
    return () => {
      window.clearInterval(timer)
    }
  }, [currentQuestionId, started])

  const recordTime = useCallback(() => {
    if (!currentQuestionId) return
    const now = Date.now()
    const delta = now - questionStartRef.current
    questionStartRef.current = now
    responseTimesRef.current[currentQuestionId] =
      (responseTimesRef.current[currentQuestionId] || 0) + delta
  }, [currentQuestionId])

  const setAnswer = useCallback((val) => {
    if (!currentQuestionId) return
    setAnswers((prev) => ({ ...prev, [currentQuestionId]: val }))
  }, [currentQuestionId])

  const goNext = useCallback(() => {
    if (currentIndex < total - 1) {
      recordTime()
      setDirection(1)
      setCurrentIndex((i) => i + 1)
    } else {
      setConfirmOpen(true)
    }
  }, [currentIndex, total, recordTime])

  const shortcuts = useMemo(() => {
    if (!currentQuestion || confirmOpen || currentQuestion.type === 'multi_select' || currentQuestion.type === 'case_study') {
      return currentQuestion && !confirmOpen ? { Enter: goNext } : {}
    }
    const map = { Enter: goNext }
    ;(currentQuestion.options || []).slice(0, 4).forEach((opt, idx) => {
      map[String(idx + 1)] = () => setAnswer(opt)
    })
    return map
  }, [currentQuestion, confirmOpen, goNext, setAnswer])

  useKeyboardShortcuts(shortcuts, Boolean(currentQuestion) && started && !loading && !error)

  const handleSubmit = useCallback(async () => {
    recordTime()
    setSubmitting(true)
    try {
      const result = await api.submitQuiz({
        student_id: student?.id || 'demo-student-01',
        quiz_id: quiz.quiz_id,
        topic_id: quiz.topic_id,
        level,
        answers,
        hints_used: hintsUsed,
        per_question_time: responseTimesRef.current,
      })
      setConfirmOpen(false)
      navigate(`/results/${encodeURIComponent(result.attempt_id)}`, {
        replace: true,
        state: { result },
      })
    } catch (err) {
      pushToast({ title: 'Submission failed', description: err?.message || 'Please retry.', variant: 'error' })
    } finally {
      setSubmitting(false)
    }
  }, [recordTime, student, quiz, level, answers, hintsUsed, navigate, pushToast])

  useEffect(() => {
    if (!currentQuestionId || !started || loading || error || submitting) return
    if (elapsedSeconds < QUESTION_TIME_LIMIT) return
    const timeout = window.setTimeout(() => {
      if (currentIndex < total - 1) {
        pushToast({
          title: 'Time up for this question',
          description: 'Moving to the next question.',
          variant: 'warning',
        })
        goNext()
      } else if (!autoSubmittedRef.current) {
        autoSubmittedRef.current = true
        pushToast({
          title: 'Time up — submitting quiz',
          description: 'Submitting your answers automatically.',
          variant: 'info',
        })
        handleSubmit()
      }
    }, 0)
    return () => window.clearTimeout(timeout)
  }, [started, elapsedSeconds, currentQuestionId, loading, error, submitting, currentIndex, total, goNext, handleSubmit, pushToast])

  return (
    <PageTransition className="max-w-3xl mx-auto space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
          Focused Quiz Mode · 30s per question
        </span>
        <div className="flex items-center gap-2">
          {source === 'ai' ? <SourceBadge source="ai" /> : null}
          {isPlacement ? <Badge tone="violet">Placement</Badge> : null}
          <LevelBadge level={level} />
          {started && total > 0 ? (
            <span className="text-xs font-medium tabular-nums text-[var(--text-muted)]">
              Q {currentIndex + 1}/{total}
            </span>
          ) : null}
        </div>
      </div>

      {quiz?.where_used ? (
        <div className="flex items-center gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3.5 py-2 text-xs text-[var(--text-muted)]">
          <Briefcase className="h-3.5 w-3.5 text-[var(--accent-cyan)] shrink-0" aria-hidden="true" />
          <span><strong className="text-[var(--text)]">Where you will use this:</strong> {quiz.where_used}</span>
        </div>
      ) : null}

      {!loading && started && total > 0 ? (
        <div className="h-2 w-full rounded-full bg-[var(--surface-2)] overflow-hidden">
          <motion.div
            className="h-full w-full rounded-full"
            style={{ transformOrigin: '0% 50%', backgroundColor: levelMeta.colorVar }}
            initial={false}
            animate={{ scaleX: progressPct / 100 }}
            transition={prefersReduced ? { duration: 0 } : springSoft}
          />
        </div>
      ) : null}

      {loading ? (
        <Card spotlight={false} className="p-8 sm:p-12 text-center space-y-5">
          <div className="mx-auto flex flex-col items-center gap-3">
            <div className="relative flex items-center justify-center">
              <span className="brand-icon !h-14 !w-14 animate-pulse">
                <Brain size={26} aria-hidden="true" />
              </span>
            </div>
            <div className="brand justify-center !text-2xl">
              <span>
                recall<span className="brand-dot">.</span>
              </span>
            </div>
          </div>
          <div className="space-y-1.5 max-w-md mx-auto">
            <h2 className="text-xl font-semibold text-[var(--text)]">
              Wait, your quiz is generating…
            </h2>
            <p className="text-xs sm:text-sm text-[var(--text-muted)]">
              Recall is crafting fresh, blind-verified {levelMeta.label} questions so every session is unique.
            </p>
          </div>
        </Card>
      ) : null}
      {!loading && error ? <ErrorState title="Unable to load quiz" message={error} onRetry={retry} /> : null}

      {!loading && !error && currentQuestion && !started ? (
        <Card spotlight={false} className="p-6 sm:p-8 space-y-6">
          <div className="space-y-2">
            <Badge tone="cyan" icon={ShieldAlert}>Before you begin</Badge>
            <h1 className="text-2xl font-bold text-[var(--text)]">
              {quiz.topic_name} — {levelMeta.label} Quiz
            </h1>
            <p className="text-sm text-[var(--text-muted)]">
              Read the instructions below. The 30-second timer starts as soon as you click <strong>Start Quiz</strong>.
            </p>
          </div>

          <ul className="space-y-3 text-sm text-[var(--text)]">
            <li className="flex items-start gap-2.5">
              <Clock className="h-4 w-4 text-[var(--warning)] shrink-0 mt-0.5" aria-hidden="true" />
              <span><strong>30 seconds per question:</strong> Each question auto-advances when the timer reaches 0s (and auto-submits on the final question).</span>
            </li>
            <li className="flex items-start gap-2.5">
              <CheckCircle2 className="h-4 w-4 text-[var(--success)] shrink-0 mt-0.5" aria-hidden="true" />
              <span><strong>{total} mixed AI questions:</strong> Includes single choice, multi-select (all-or-nothing), code output, and scenario questions.</span>
            </li>
            <li className="flex items-start gap-2.5">
              <ShieldAlert className="h-4 w-4 text-[var(--accent-violet)] shrink-0 mt-0.5" aria-hidden="true" />
              <span><strong>Focused mode:</strong> Once you move forward, you cannot return to previous questions or leave until you submit.</span>
            </li>
          </ul>

          <div className="pt-2">
            <Button size="lg" onClick={() => setStarted(true)} className="w-full sm:w-auto">
              <Play className="h-4 w-4" aria-hidden="true" />
              Start Quiz ({total} questions)
            </Button>
          </div>
        </Card>
      ) : null}

      {!loading && !error && currentQuestion && started ? (
        <>
          <AnimatePresence mode="wait" custom={direction}>
            <motion.div
              key={currentQuestion.id}
              custom={direction}
              variants={prefersReduced ? undefined : slideDirection}
              initial={prefersReduced ? { opacity: 0 } : 'enter'}
              animate={prefersReduced ? { opacity: 1 } : 'center'}
              exit={prefersReduced ? { opacity: 0 } : 'exit'}
            >
              <Card spotlight={false} className="p-5 sm:p-8 space-y-5">
                <div className="flex items-center justify-between gap-3">
                  <p className="text-xs font-medium uppercase tracking-wider text-[var(--accent-cyan)]">
                    {quiz.topic_name} · Target {levelMeta.targetMinutes}
                  </p>
                  <QuestionTimerRing seconds={elapsedSeconds} limit={QUESTION_TIME_LIMIT} />
                </div>

                <QuestionRenderer
                  question={currentQuestion}
                  value={answers[currentQuestion.id]}
                  onChange={setAnswer}
                />

                <HintDrawer
                  hint={currentQuestion.hint}
                  hintsAllowed={levelMeta.hintsAllowed}
                  usedCount={hintsUsed.length}
                  isOpenForCurrent={hintsUsed.includes(currentQuestion.id)}
                  onReveal={() => {
                    if (!hintsUsed.includes(currentQuestion.id)) {
                      setHintsUsed((prev) => [...prev, currentQuestion.id])
                    }
                  }}
                />

                <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-[var(--border)] text-xs text-[var(--text-muted)]">
                  <span className="inline-flex items-center gap-1.5">
                    <Keyboard className="h-3.5 w-3.5" aria-hidden="true" />
                    Keys: 1–4 select (single choice) · Enter next
                  </span>
                  <span className="tabular-nums">{answeredCount}/{total} answered</span>
                </div>
              </Card>
            </motion.div>
          </AnimatePresence>

          <div className="flex items-center justify-end gap-3">
            {currentIndex < total - 1 ? (
              <Button onClick={goNext}>
                Next
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            ) : (
              <Button onClick={() => setConfirmOpen(true)}>
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                Submit quiz
              </Button>
            )}
          </div>
        </>
      ) : null}

      <Modal
        open={confirmOpen}
        onClose={() => setConfirmOpen(false)}
        title="Submit your answers?"
        description={`Ready to score your ${levelMeta.label} quiz for ${quiz?.topic_name || 'this topic'}?`}
        footer={
          <>
            <Button variant="ghost" onClick={() => setConfirmOpen(false)} disabled={submitting}>Review again</Button>
            <Button onClick={handleSubmit} loading={submitting}>Submit &amp; see results</Button>
          </>
        }
      />
    </PageTransition>
  )
}
