import authFixture from '../mocks/auth.json'
import metricsSnapshot from '../mocks/metrics_snapshot.json'
import { LEVELS } from '../config/levels'
import { riskFromProbability } from '../utils/risk'
import { getAllTopicEntries, getTopicEntry } from './mockContentLoader'
import { mockStore } from './mockState'

function clone(data) {
  return JSON.parse(JSON.stringify(data))
}

async function delay() {
  await new Promise((r) => window.setTimeout(r, 200 + Math.floor(Math.random() * 200)))
}

export async function mockGetSubjects() {
  await delay()
  const seen = new Map()
  for (const entry of getAllTopicEntries()) {
    const name = entry.meta.topic.subject
    const slug = name.toLowerCase().replace(/\s+/g, '-')
    if (!seen.has(slug)) {
      seen.set(slug, { slug, name, description: `${name} curriculum track.` })
    }
  }
  return { subjects: Array.from(seen.values()) }
}

export async function mockLogSession(payload) {
  await delay()
  const record = {
    id: `sess-${Date.now().toString(36)}`,
    student_id: authFixture.student.id,
    topic_id: payload.topic_id,
    level: payload.level || 'beginner',
    session_type: payload.session_type || 'study',
    duration_minutes: Number(payload.duration_minutes) || 15,
    notes: payload.notes || '',
    timestamp: new Date().toISOString(),
  }
  mockStore.sessions.unshift(record)
  const stat = mockStore.levelStats[payload.topic_id]?.[record.level]
  if (stat && stat.best_score !== null && record.session_type === 'revision') {
    stat.days_since_revision = 0
    stat.retention_estimate = Math.min(96, stat.retention_estimate + 8)
    stat.probability = Number(Math.max(0.10, (100 - stat.retention_estimate) / 100).toFixed(2))
    stat.risk = riskFromProbability(stat.probability)
  }
  return clone(record)
}

export async function mockGetSessions() {
  await delay()
  const by_topic = {}
  let total_minutes = 0
  for (const s of mockStore.sessions) {
    const m = Number(s.duration_minutes) || 0
    total_minutes += m
    by_topic[s.topic_id] = (by_topic[s.topic_id] || 0) + m
  }
  return { sessions: clone(mockStore.sessions), total_minutes, by_topic }
}

export async function mockGetRecommendation({ topic_id: topicId, level = 'beginner' }) {
  await delay()
  const stat = mockStore.levelStats[topicId]?.[level] || { risk: 'medium', retention_estimate: 60 }
  const entry = getTopicEntry(topicId)
  const topicName = entry?.meta?.topic?.name || topicId
  const rec = {
    id: `rec-${Date.now().toString(36)}`,
    topic: topicName,
    topic_id: topicId,
    level,
    risk: stat.risk,
    priority: stat.risk === 'high' ? 'High' : stat.risk === 'medium' ? 'Medium' : 'Maintenance',
    recommendation: `Current demo estimate places ${topicName} (${level}) at ${stat.risk} forgetting risk (${stat.retention_estimate}% est. retention). Start with active recall before checking hints.`,
    revision_plan: [
      { day: 'Day 1', activity: `Review core ${topicName} rules and predict one code output`, minutes: 15 },
      { day: 'Day 3', activity: `Retake ${LEVELS[level]?.label || level} quiz without hints`, minutes: 10 },
      { day: 'Day 5', activity: 'Complete one hands-on mini challenge', minutes: 15 },
    ],
    weak_concepts: [`${topicName} edge cases`, `${LEVELS[level]?.label || level} application`],
    practice_activities: [
      `Summarize one key ${topicName} rule in two sentences from memory`,
      'Walk through a real-world example on the Topic Detail page',
    ],
    short_assessment: { prompt: `Quick 3-question recall check on ${topicName} (${level})`, question_count: 3, level },
    disclaimer: 'AI generated study guidance based on current demo estimates. It does not determine your risk score.',
    generated_by: {
      provider: 'mock',
      model: 'mock/gemini-3.5-flash-lite',
      prompt_version: 'recommendation_v1',
    },
    provider: 'mock',
    prompt_version: 'recommendation_v1',
    ai_generated: true,
    fallback: false,
    cached: false,
    created_at: new Date().toISOString(),
  }
  mockStore.recommendations.unshift(rec)
  return clone(rec)
}

export async function mockListRecommendations() {
  await delay()
  return { recommendations: clone(mockStore.recommendations) }
}

export async function mockGetEvaluationModel() {
  await delay()
  return { available: true, ...clone(metricsSnapshot) }
}

export async function mockGetEvaluationSystem() {
  await delay()
  return {
    status: 'ok',
    db_ok: true,
    llm_provider: 'mock',
    gemini_model_quality: 'gemini-4-hydrogen',
    gemini_model_fast: 'gemini-3.5-flash-lite',
    gemini_model: 'gemini-3.5-flash-lite',
    demo_mode: true,
    clock_offset_days: mockStore.clockOffsetDays,
    db_backend: 'frontend-mock',
    model_loaded: true,
    quiz_validation_summary: {
      total_seed_questions: 72,
      valid_questions: 72,
      invalid_questions: 0,
      duplicate_prompts: 0,
      single_correct_check_passed: true,
    },
  }
}

export async function mockSubmitFeedback(payload) {
  await delay()
  const rec = { id: `fb-${Date.now().toString(36)}`, ...payload, created_at: new Date().toISOString() }
  mockStore.feedback.push(rec)
  return { ok: true, id: rec.id }
}

export async function mockExportPrivacyData() {
  await delay()
  return {
    exported_at: new Date().toISOString(),
    student: authFixture.student,
    consent: { accepted: true },
    attempts: Object.values(mockStore.attempts),
    learning_sessions: mockStore.sessions,
    recommendations: mockStore.recommendations,
    feedback: mockStore.feedback,
    completed_challenges: Array.from(mockStore.completedChallenges),
  }
}

export async function mockDeletePrivacyData() {
  await delay()
  mockStore.sessions = []
  mockStore.recommendations = []
  mockStore.feedback = []
  mockStore.attempts = {}
  return { ok: true, deleted_counts: { users: 1 } }
}

export async function mockGetDemoStatus() {
  await delay()
  const shifted = new Date()
  shifted.setDate(shifted.getDate() + mockStore.clockOffsetDays)
  return { demo_mode: true, offset_days: mockStore.clockOffsetDays, current_time: shifted.toISOString() }
}

export async function mockAdvanceDemoDays(days = 3) {
  await delay()
  mockStore.clockOffsetDays += Number(days) || 0
  for (const tid of Object.keys(mockStore.levelStats)) {
    for (const lvl of Object.keys(mockStore.levelStats[tid])) {
      const s = mockStore.levelStats[tid][lvl]
      if (s.best_score !== null) {
        s.days_since_revision = (s.days_since_revision || 0) + Number(days)
        s.retention_estimate = Math.max(15, Math.round(s.retention_estimate * Math.exp(-Number(days) * 0.08)))
        s.probability = Number(Math.min(0.92, (100 - s.retention_estimate) / 100).toFixed(2))
        s.risk = riskFromProbability(s.probability)
      }
    }
  }
  const shifted = new Date()
  shifted.setDate(shifted.getDate() + mockStore.clockOffsetDays)
  return { ok: true, offset_days: mockStore.clockOffsetDays, current_time: shifted.toISOString() }
}

export async function mockSeedDemoStudent() {
  await delay()
  mockStore.clockOffsetDays = 0
  return { ok: true, student: authFixture.student, seeded_attempts: 7, seeded_sessions: 3 }
}

export async function mockAnalyzeSyllabus({ text = '' }) {
  await delay()
  const parts = text
    .split(/[\n,]+/)
    .map((s) => s.replace(/^[-*•\s]+/, '').trim())
    .filter(Boolean)
    .slice(0, 6)
  const items = parts.length ? parts : ['Core concepts', 'Applied practice']
  return {
    subtopics: items.map((name, idx) => ({
      name: name.slice(0, 60),
      difficulty: Math.min(5, 2 + (idx % 3)),
      prerequisites: idx > 0 ? [items[idx - 1].slice(0, 40)] : [],
    })),
    generated_by: { provider: 'mock', model: 'mock/gemini-3.5-flash-lite', prompt_version: 'syllabus_v1' },
    provider: 'mock',
    ai_generated: true,
    fallback: false,
    cached: false,
  }
}
