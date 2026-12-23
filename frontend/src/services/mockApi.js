import authFixture from '../mocks/auth.json'
import tutorFixture from '../mocks/tutor.json'
import {
  getNextLevel,
  getNextLevelRecommendation,
  LEVELS,
  MULTI_SELECT_SCORING,
  UNLOCK_THRESHOLD,
} from '../config/levels'
import { riskFromProbability } from '../utils/risk'
import { ApiError } from './http'
import {
  getAllTopicEntries,
  getPublicQuizQuestions,
  getRawLevelQuestions,
  getTopicEntry,
} from './mockContentLoader'
import {
  buildDashboardSnapshot,
  buildLevelsArray,
  buildPracticeProgress,
  buildPredictionForLevel,
  mockStore,
} from './mockState'

const SIMULATED_ERROR_RATE = 0.03
const failedOnceKeys = new Set()

function clone(data) {
  return JSON.parse(JSON.stringify(data))
}

async function simulateNetwork(key, { allowError = true } = {}) {
  const delay = 220 + Math.floor(Math.random() * 280)
  await new Promise((resolve) => window.setTimeout(resolve, delay))
  if (
    allowError &&
    !failedOnceKeys.has(key) &&
    mockStore.lastErrorCount < 1 &&
    Math.random() < SIMULATED_ERROR_RATE
  ) {
    failedOnceKeys.add(key)
    mockStore.lastErrorCount += 1
    throw new ApiError('Temporary demo network hiccup. Click Retry to load again.', {
      status: 503,
      code: 'MOCK_TRANSIENT_ERROR',
    })
  }
  mockStore.lastErrorCount = 0
}

export async function mockGetTopics() {
  await simulateNetwork('topics')
  const topics = getAllTopicEntries().map((entry) => {
    const id = entry.meta.topic.topic_id
    const levels = buildLevelsArray(id)
    const lastScored = levels.filter((l) => l.best_score !== null).pop()
    return {
      ...entry.meta.topic,
      last_score: lastScored?.best_score ?? null,
      levels,
    }
  })
  return { topics: clone(topics) }
}

export async function mockGetTopicDetail(topicId) {
  await simulateNetwork(`topic:${topicId}`)
  const entry = getTopicEntry(topicId)
  if (!entry) throw new ApiError('Topic not found.', { status: 404 })
  const challenges = {}
  for (const lvl of ['beginner', 'intermediate', 'hard']) {
    challenges[lvl] = (entry.meta.challenges[lvl] || []).map((c) => ({
      ...c,
      completed: mockStore.completedChallenges.has(c.id),
    }))
  }
  return clone({
    topic: entry.meta.topic,
    real_world: entry.meta.real_world,
    challenges,
    materials: [
      { title: `${entry.meta.topic.name} Quick Reference`, kind: 'reference', summary: entry.meta.topic.description },
      { title: 'Applied Scenarios Checklist', kind: 'guide', summary: `Where used: ${entry.meta.topic.where_used}` },
    ],
    practice_progress: buildPracticeProgress(topicId),
    levels: buildLevelsArray(topicId),
  })
}

export async function mockGetQuiz(topicId, { level = 'beginner', count, source = 'bank' } = {}) {
  const safeLevel = LEVELS[level] ? level : 'beginner'
  await simulateNetwork(`quiz:${topicId}:${safeLevel}:${source}`)
  const entry = getTopicEntry(topicId)
  if (!entry) throw new ApiError('No quiz found for this topic.', { status: 404 })
  const targetCount = count || LEVELS[safeLevel].questionCount
  const questions = getPublicQuizQuestions(topicId, safeLevel, targetCount)
  return clone({
    quiz_id: `quiz-${topicId}-${safeLevel}`,
    topic_id: topicId,
    topic_name: entry.meta.topic.name,
    where_used: entry.meta.topic.where_used,
    level: safeLevel,
    source,
    multi_select_scoring: MULTI_SELECT_SCORING,
    hints_allowed: LEVELS[safeLevel].hintsAllowed === Infinity ? null : LEVELS[safeLevel].hintsAllowed,
    questions,
  })
}

function gradeQuestion(q, submittedAnswer) {
  if (q.type === 'multi_select') {
    const chosen = Array.isArray(submittedAnswer) ? [...submittedAnswer].sort() : []
    const expected = [...(q.correct_answers || [])].sort()
    const correct =
      chosen.length === expected.length && chosen.every((v, i) => v === expected[i])
    return {
      id: q.id,
      type: q.type,
      prompt: q.prompt,
      correct,
      your_answer: chosen,
      correct_answer: q.correct_answers || [],
      explanation: q.explanation,
      real_world_takeaway: q.real_world_takeaway,
      wrong_option_reasons: q.wrong_option_reasons || {},
    }
  }
  if (q.type === 'case_study') {
    const subMap = submittedAnswer && typeof submittedAnswer === 'object' ? submittedAnswer : {}
    const subReviews = (q.sub_questions || []).map((sub) => {
      const yours = subMap[sub.id] ?? ''
      return {
        id: sub.id,
        prompt: sub.prompt,
        correct: yours === sub.correct_answer,
        your_answer: yours,
        correct_answer: sub.correct_answer,
        explanation: sub.explanation,
      }
    })
    return {
      id: q.id,
      type: q.type,
      prompt: q.prompt,
      correct: subReviews.length > 0 && subReviews.every((s) => s.correct),
      your_answer: subReviews.map((s) => s.your_answer).join(' · '),
      correct_answer: subReviews.map((s) => s.correct_answer).join(' · '),
      sub_reviews: subReviews,
      explanation: q.explanation,
      real_world_takeaway: q.real_world_takeaway,
      wrong_option_reasons: {},
    }
  }
  const yours = submittedAnswer ?? ''
  return {
    id: q.id,
    type: q.type,
    prompt: q.prompt,
    correct: yours === q.correct_answer,
    your_answer: yours,
    correct_answer: q.correct_answer,
    explanation: q.explanation,
    real_world_takeaway: q.real_world_takeaway,
    wrong_option_reasons: q.wrong_option_reasons || {},
  }
}

export async function mockSubmitQuiz(payload) {
  const { topic_id: topicId, level = 'beginner', answers = {}, hints_used = [] } = payload
  const safeLevel = LEVELS[level] ? level : 'beginner'
  await simulateNetwork(`submit:${topicId}:${safeLevel}`, { allowError: false })
  const entry = getTopicEntry(topicId)
  const rawQuestions = getRawLevelQuestions(topicId, safeLevel)
  if (!entry || !rawQuestions) throw new ApiError('Unknown topic or level.', { status: 404 })

  const review = rawQuestions.map((q) => gradeQuestion(q, answers[q.id]))
  const totalQuestions = review.length
  const correctAnswers = review.filter((r) => r.correct).length
  const accuracy = totalQuestions > 0 ? Math.round((correctAnswers / totalQuestions) * 100) : 0

  const stat = mockStore.levelStats[topicId][safeLevel]
  const previousPrediction = {
    risk: stat.risk,
    probability: stat.probability,
    retention_estimate: stat.retention_estimate,
  }

  const targetProb =
    accuracy >= 80
      ? Math.max(0.12, stat.probability - 0.30)
      : accuracy >= UNLOCK_THRESHOLD
        ? Math.max(0.24, stat.probability - 0.16)
        : Math.min(0.86, stat.probability + 0.08)
  const probability = Number(targetProb.toFixed(2))
  const risk = riskFromProbability(probability)
  const retentionEstimate = Math.min(96, Math.max(25, Math.round((1 - probability) * 100)))

  stat.best_score = stat.best_score === null ? accuracy : Math.max(stat.best_score, accuracy)
  stat.last_attempt = new Date().toISOString().slice(0, 10)
  stat.risk = risk
  stat.probability = probability
  stat.retention_estimate = retentionEstimate
  stat.days_since_revision = 0

  const unlockedLevels = []
  const nextLevel = getNextLevel(safeLevel)
  if (accuracy >= UNLOCK_THRESHOLD && nextLevel && !mockStore.unlocks[topicId][nextLevel]) {
    mockStore.unlocks[topicId][nextLevel] = true
    unlockedLevels.push(nextLevel)
  }

  mockStore.totalAttempts += 1
  mockStore.accuracySum += accuracy
  mockStore.accuracyTrend.push({
    date: new Date().toLocaleDateString('en-US', { month: 'short', day: '2-digit' }),
    accuracy,
  })
  if (mockStore.accuracyTrend.length > 12) mockStore.accuracyTrend.shift()

  const prediction = { risk, probability, retention_estimate: retentionEstimate }
  const attemptId = `att-${Date.now().toString(36)}`
  const result = {
    attempt_id: attemptId,
    topic_id: topicId,
    topic_name: entry.meta.topic.name,
    level: safeLevel,
    correct_answers: correctAnswers,
    total_questions: totalQuestions,
    accuracy,
    hints_used_count: hints_used.length,
    review,
    prediction,
    previous_prediction: previousPrediction,
    level_progress: Math.min(100, stat.best_score),
    unlock_threshold: UNLOCK_THRESHOLD,
    unlocked_levels: unlockedLevels,
    next_level_recommendation: getNextLevelRecommendation(safeLevel, accuracy, risk),
    real_world_highlights: entry.meta.real_world.slice(0, 2),
  }
  mockStore.attempts[attemptId] = result
  return clone(result)
}

export async function mockGetAttempt(attemptId) {
  await simulateNetwork(`attempt:${attemptId}`, { allowError: false })
  const attempt = mockStore.attempts[attemptId]
  if (!attempt) throw new ApiError('Attempt details were not found in this demo session.', { status: 404 })
  return clone(attempt)
}

export async function mockGetDashboard() {
  await simulateNetwork('dashboard')
  return clone(buildDashboardSnapshot())
}

export async function mockGetPrediction(_studentId, topicId, level = 'beginner') {
  const safeLevel = LEVELS[level] ? level : 'beginner'
  await simulateNetwork(`prediction:${topicId}:${safeLevel}`)
  const pred = buildPredictionForLevel(topicId, safeLevel)
  if (!pred) throw new ApiError('No prediction available for this topic and level.', { status: 404 })
  return clone(pred)
}

export async function mockGetPlan() {
  await simulateNetwork('plan')
  return clone(mockStore.plan)
}

export async function mockCompletePlanItem(itemId) {
  await simulateNetwork(`complete:${itemId}`, { allowError: false })
  mockStore.plan.items = mockStore.plan.items.filter((i) => i.id !== itemId)
  return { ok: true }
}

export async function mockCompleteChallenge(challengeId, topicId, completed = true) {
  await simulateNetwork(`challenge:${challengeId}`, { allowError: false })
  if (completed) mockStore.completedChallenges.add(challengeId)
  else mockStore.completedChallenges.delete(challengeId)
  return { ok: true, practice_progress: buildPracticeProgress(topicId) }
}

export async function mockExplainWithTutor({ topic_id: topicId, level = 'beginner', question = '' }) {
  const safeLevel = LEVELS[level] ? level : 'beginner'
  await simulateNetwork(`tutor:${topicId}:${safeLevel}`)
  const topicText = tutorFixture.by_topic[topicId]
  const answer =
    topicText?.[safeLevel] ||
    `Let's unpack **${topicId}** at the **${LEVELS[safeLevel].label}** level for your question: *"${question}"*. Start from the core rule, test it on a tiny verified example, and connect it to where you will use it in real work.`
  return { answer, reply: answer, level: safeLevel, source: 'demo' }
}

export async function mockGenerateQuiz({ topic_id: topicId, level = 'beginner' }) {
  const safeLevel = LEVELS[level] ? level : 'beginner'
  await simulateNetwork(`genquiz:${topicId}:${safeLevel}`)
  const list = tutorFixture.generated_quizzes[topicId] || tutorFixture.generated_quizzes.default
  return { questions: clone(list), level: safeLevel }
}

export async function mockLogin({ email }) {
  await simulateNetwork('login', { allowError: false })
  return { token: authFixture.token, student: { ...authFixture.student, email: email || authFixture.student.email } }
}

export async function mockRegister({ name, email }) {
  await simulateNetwork('register', { allowError: false })
  return {
    token: authFixture.token,
    student: { id: `demo-${Date.now().toString(36)}`, name: name?.trim() || authFixture.student.name, email: email || authFixture.student.email },
  }
}

export {
  mockAdvanceDemoDays,
  mockDeletePrivacyData,
  mockExportPrivacyData,
  mockGetDemoStatus,
  mockGetEvaluationModel,
  mockGetEvaluationSystem,
  mockGetRecommendation,
  mockGetSessions,
  mockGetSubjects,
  mockListRecommendations,
  mockLogSession,
  mockSeedDemoStudent,
  mockSubmitFeedback,
} from './mockExtras'
