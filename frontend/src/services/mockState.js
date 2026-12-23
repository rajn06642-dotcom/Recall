import { LEVEL_ORDER, LEVELS, UNLOCK_THRESHOLD } from '../config/levels'
import { riskFromProbability } from '../utils/risk'
import { getAllTopicEntries, getTopicEntry } from './mockContentLoader'

function isoWithOffset(dayOffset) {
  const d = new Date()
  d.setHours(0, 0, 0, 0)
  d.setDate(d.getDate() + dayOffset)
  return d.toISOString().slice(0, 10)
}

// Initial demo mastery baseline (strictly mock fixture state)
const INITIAL_STATS = {
  'python-fundamentals': {
    beginner: { best_score: 83, last_attempt: isoWithOffset(-3), risk: 'low', probability: 0.22, retention_estimate: 84, days_since_revision: 3 },
    intermediate: { best_score: 50, last_attempt: isoWithOffset(-8), risk: 'high', probability: 0.72, retention_estimate: 43, days_since_revision: 8 },
    hard: { best_score: null, last_attempt: null, risk: 'medium', probability: 0.50, retention_estimate: 50, days_since_revision: null },
  },
  'pandas-analysis': {
    beginner: { best_score: 50, last_attempt: isoWithOffset(-7), risk: 'high', probability: 0.68, retention_estimate: 47, days_since_revision: 7 },
    intermediate: { best_score: null, last_attempt: null, risk: 'medium', probability: 0.50, retention_estimate: 50, days_since_revision: null },
    hard: { best_score: null, last_attempt: null, risk: 'medium', probability: 0.50, retention_estimate: 50, days_since_revision: null },
  },
  'ml-basics': {
    beginner: { best_score: 83, last_attempt: isoWithOffset(-2), risk: 'low', probability: 0.19, retention_estimate: 87, days_since_revision: 2 },
    intermediate: { best_score: 67, last_attempt: isoWithOffset(-5), risk: 'medium', probability: 0.46, retention_estimate: 66, days_since_revision: 5 },
    hard: { best_score: null, last_attempt: null, risk: 'medium', probability: 0.50, retention_estimate: 50, days_since_revision: null },
  },
  'sql-applications': {
    beginner: { best_score: 100, last_attempt: isoWithOffset(-1), risk: 'low', probability: 0.14, retention_estimate: 92, days_since_revision: 1 },
    intermediate: { best_score: 67, last_attempt: isoWithOffset(-4), risk: 'medium', probability: 0.44, retention_estimate: 68, days_since_revision: 4 },
    hard: { best_score: null, last_attempt: null, risk: 'medium', probability: 0.50, retention_estimate: 50, days_since_revision: null },
  },
}

function buildInitialUnlocks() {
  const unlocks = {}
  for (const entry of getAllTopicEntries()) {
    const id = entry.meta.topic.topic_id
    const s = INITIAL_STATS[id]
    unlocks[id] = {
      beginner: true,
      intermediate: (s.beginner.best_score ?? 0) >= UNLOCK_THRESHOLD,
      hard: (s.intermediate.best_score ?? 0) >= UNLOCK_THRESHOLD,
    }
  }
  return unlocks
}

export const mockStore = {
  levelStats: JSON.parse(JSON.stringify(INITIAL_STATS)),
  unlocks: buildInitialUnlocks(),
  completedChallenges: new Set(['py-ch-b1', 'sql-ch-b1']),
  totalAttempts: 9,
  accuracySum: 642,
  accuracyTrend: [
    { date: 'Dec 06', accuracy: 58 },
    { date: 'Dec 08', accuracy: 67 },
    { date: 'Dec 11', accuracy: 62 },
    { date: 'Dec 13', accuracy: 74 },
    { date: 'Dec 15', accuracy: 83 },
    { date: 'Dec 17', accuracy: 70 },
    { date: 'Dec 19', accuracy: 83 },
  ],
  plan: {
    streak_days: 4,
    streak_target: 7,
    items: [
      { id: 'plan-1', topic_id: 'python-fundamentals', topic_name: 'Python Fundamentals', level: 'intermediate', due_date: isoWithOffset(0), minutes: 10, priority: 'Critical', risk: 'high' },
      { id: 'plan-2', topic_id: 'pandas-analysis', topic_name: 'Data Analysis with Pandas', level: 'beginner', due_date: isoWithOffset(0), minutes: 8, priority: 'High', risk: 'high' },
      { id: 'plan-3', topic_id: 'ml-basics', topic_name: 'Machine Learning Basics', level: 'intermediate', due_date: isoWithOffset(1), minutes: 10, priority: 'Medium', risk: 'medium' },
      { id: 'plan-4', topic_id: 'sql-applications', topic_name: 'SQL for Applications', level: 'intermediate', due_date: isoWithOffset(2), minutes: 12, priority: 'Medium', risk: 'medium' },
      { id: 'plan-5', topic_id: 'python-fundamentals', topic_name: 'Python Fundamentals', level: 'beginner', due_date: isoWithOffset(4), minutes: 6, priority: 'Maintenance', risk: 'low' },
      { id: 'plan-6', topic_id: 'sql-applications', topic_name: 'SQL for Applications', level: 'beginner', due_date: isoWithOffset(5), minutes: 6, priority: 'Maintenance', risk: 'low' },
    ],
  },
  attempts: {},
  sessions: [
    { id: 'sess-seed-1', student_id: 'demo-student-01', topic_id: 'python-fundamentals', level: 'beginner', session_type: 'revision', duration_minutes: 20, notes: 'Practised dict.get() and slicing', timestamp: isoWithOffset(-3) + 'T10:30:00Z' },
    { id: 'sess-seed-2', student_id: 'demo-student-01', topic_id: 'pandas-analysis', level: 'beginner', session_type: 'study', duration_minutes: 25, notes: 'Audited missing values in CSV sample', timestamp: isoWithOffset(-2) + 'T14:15:00Z' },
    { id: 'sess-seed-3', student_id: 'demo-student-01', topic_id: 'sql-applications', level: 'intermediate', session_type: 'revision', duration_minutes: 15, notes: 'Compared LEFT JOIN vs INNER JOIN counts', timestamp: isoWithOffset(-1) + 'T16:40:00Z' },
  ],
  recommendations: [],
  feedback: [],
  clockOffsetDays: 0,
  lastErrorCount: 0,
}

export function buildLevelsArray(topicId) {
  const entry = getTopicEntry(topicId)
  if (!entry) return []
  return LEVEL_ORDER.map((lvl) => {
    const stat = mockStore.levelStats[topicId][lvl]
    const unlocked = Boolean(mockStore.unlocks[topicId][lvl])
    return {
      level: lvl,
      question_count: (entry.questions[lvl] || []).length,
      target_minutes: LEVELS[lvl].targetMinutes,
      unlocked,
      best_score: stat.best_score,
      last_attempt: stat.last_attempt,
      risk: stat.risk,
      probability: stat.probability,
      retention_estimate: stat.retention_estimate,
      days_since_revision: stat.days_since_revision,
      risk_source: stat.best_score !== null ? 'heuristic' : 'heuristic',
      next_review_at: isoWithOffset(stat.risk === 'high' ? 0 : stat.risk === 'medium' ? 2 : 5),
    }
  })
}

export function buildPracticeProgress(topicId) {
  const entry = getTopicEntry(topicId)
  if (!entry) return { total: 0, completed: 0, by_level: {} }
  let total = 0
  let completed = 0
  const by_level = {}
  for (const lvl of LEVEL_ORDER) {
    const list = entry.meta.challenges[lvl] || []
    const done = list.filter((c) => mockStore.completedChallenges.has(c.id)).length
    total += list.length
    completed += done
    by_level[lvl] = { completed: done, total: list.length }
  }
  return { total, completed, by_level }
}

export function buildPredictionForLevel(topicId, level = 'beginner') {
  const stat = mockStore.levelStats[topicId]?.[level]
  if (!stat) return null
  const todayDay = stat.days_since_revision ?? 0
  const decayFactor = level === 'hard' ? 0.045 : level === 'intermediate' ? 0.036 : 0.028
  const startRet = stat.best_score !== null ? Math.min(98, Math.max(60, stat.best_score + 10)) : 80
  const days = [0, 2, 4, 6, 8, 12, 16, 20, 25, 30]
  if (!days.includes(todayDay) && todayDay >= 0 && todayDay <= 30) {
    days.push(todayDay)
    days.sort((a, b) => a - b)
  }
  const curve = days.map((day) => {
    const heuristic = Math.round(100 * Math.exp(-day * 0.038))
    const rawModel = startRet * Math.exp(-day * decayFactor)
    const model = day === todayDay && stat.best_score !== null
      ? stat.retention_estimate
      : Math.max(15, Math.min(99, Math.round(rawModel)))
    return { day, heuristic, model }
  })
  const stabilityDays = Number((level === 'hard' ? 2.4 : level === 'intermediate' ? 3.2 : 4.5 + (stat.best_score || 50) / 50).toFixed(1))
  const nextReviewOffset = stat.risk === 'high' ? 0 : stat.risk === 'medium' ? 2 : 5
  return {
    topic_id: topicId,
    level,
    risk: stat.risk || riskFromProbability(stat.probability),
    probability: stat.probability,
    retention_estimate: stat.retention_estimate,
    retention_estimate_now: Number((stat.retention_estimate / 100).toFixed(2)),
    stability_days: stabilityDays,
    next_review_at: isoWithOffset(nextReviewOffset),
    risk_source: 'heuristic',
    today_day: todayDay,
    review_count: stat.days_since_revision == null && stat.best_score == null ? 0 : 1,
    forecast: [0, 1, 3, 7].map(days => ({
      days_ahead: days, recall: Math.round(stat.retention_estimate * Math.exp(-days * decayFactor)),
    })),
    curve,
    feature_importance: [
      { feature: `Days since ${LEVELS[level].label} revision`, weight: 0.31 },
      { feature: 'Best quiz accuracy on level', weight: 0.25 },
      { feature: `Level difficulty (${LEVELS[level].label})`, weight: 0.17 },
      { feature: 'Avg response time', weight: 0.12 },
      { feature: 'Hints used', weight: 0.09 },
      { feature: 'Prior attempt spacing', weight: 0.06 },
    ],
    data_source: 'Synthetic student traces and public educational quiz logs (demo fixture — exact split not measured).',
  }
}

export function buildDashboardSnapshot() {
  const entries = getAllTopicEntries()
  const mastery_matrix = []
  const topics = []
  let retentionSum = 0
  let highRiskCount = 0

  for (const entry of entries) {
    const id = entry.meta.topic.topic_id
    const levels = buildLevelsArray(id)
    for (const l of levels) {
      mastery_matrix.push({
        topic_id: id,
        topic_name: entry.meta.topic.name,
        level: l.level,
        accuracy: l.best_score,
        risk: l.risk,
        retention_estimate: l.retention_estimate,
        unlocked: l.unlocked,
      })
      if (l.best_score !== null) {
        retentionSum += l.retention_estimate
        if (l.risk === 'high') highRiskCount += 1
      }
    }
    const practiced = levels.filter((l) => l.best_score !== null)
    const avgRet = practiced.length
      ? Math.round(practiced.reduce((s, l) => s + l.retention_estimate, 0) / practiced.length)
      : 50
    const worstProb = Math.max(...(practiced.length ? practiced : levels).map((l) => l.probability))
    topics.push({
      topic_id: id,
      name: entry.meta.topic.name,
      risk: riskFromProbability(worstProb),
      probability: worstProb,
      retention_estimate: avgRet,
      days_since_revision: Math.min(...practiced.map((l) => l.days_since_revision ?? 0), 99),
    })
  }

  const practicedCount = mastery_matrix.filter((m) => m.accuracy !== null).length || 1
  const total_study_minutes = mockStore.sessions.reduce((s, r) => s + Number(r.duration_minutes || 0), 0)
  return {
    total_attempts: mockStore.totalAttempts,
    average_accuracy: Math.round(mockStore.accuracySum / Math.max(1, mockStore.totalAttempts)),
    overall_retention: Math.round(retentionSum / practicedCount),
    topics_at_risk: highRiskCount,
    total_study_minutes,
    streak_days: mockStore.plan.streak_days,
    accuracy_trend: [...mockStore.accuracyTrend],
    topics,
    mastery_matrix,
    behaviour_insights: [
      { kind: 'warning', title: 'High forgetting risk on Python Fundamentals (Intermediate)', detail: '8 days since last revision; review mutable defaults and aliasing.' },
      { kind: 'warning', title: 'High forgetting risk on Data Analysis with Pandas (Beginner)', detail: 'Best score 50%; schedule a focused active-recall block.' },
      { kind: 'tip', title: 'Strong recent recall on SQL for Applications (Beginner)', detail: 'Best score 100%; ready to advance past the 70% unlock rule.' },
    ],
  }
}
