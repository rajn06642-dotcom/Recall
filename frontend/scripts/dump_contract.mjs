/**
 * Dumps representative JSON payloads for every Phase 1 mock endpoint into
 * `backend/tests/contract/*.json` so backend contract tests can verify
 * recursive key compatibility automatically.
 *
 * Run from `frontend/`:
 *   node scripts/dump_contract.mjs
 */

import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const FRONTEND_ROOT = path.resolve(__dirname, '..')
const OUT_DIR = path.resolve(FRONTEND_ROOT, '..', 'backend', 'tests', 'contract')
const MOCKS_DIR = path.join(FRONTEND_ROOT, 'src', 'mocks')
const CONTENT_DIR = path.join(MOCKS_DIR, 'content')

fs.mkdirSync(OUT_DIR, { recursive: true })

const readJson = (p) => JSON.parse(fs.readFileSync(p, 'utf8'))
const writeContract = (name, data) => {
  fs.writeFileSync(path.join(OUT_DIR, `${name}.json`), JSON.stringify(data, null, 2))
}

const SLUGS = ['python-fundamentals', 'pandas-analysis', 'ml-basics', 'sql-applications']
const LEVELS = ['beginner', 'intermediate', 'hard']
const LEVEL_MINUTES = { beginner: '5 to 8 min', intermediate: '8 to 12 min', hard: '12 to 18 min' }
const UNLOCK_THRESHOLD = 70

const auth = readJson(path.join(MOCKS_DIR, 'auth.json'))
const metrics = readJson(path.join(MOCKS_DIR, 'metrics_snapshot.json'))

const isoOffset = (d) => {
  const dt = new Date()
  dt.setHours(0, 0, 0, 0)
  dt.setDate(dt.getDate() + d)
  return dt.toISOString().slice(0, 10)
}

function stripAnswers(q) {
  const base = { id: q.id, type: q.type, level: q.level, prompt: q.prompt, tags: q.tags || [] }
  if (q.scenario) base.scenario = { ...q.scenario }
  if (q.code) base.code = { ...q.code }
  if (q.hint) base.hint = q.hint
  if (q.options) base.options = [...q.options]
  if (q.sub_questions) {
    base.sub_questions = q.sub_questions.map((s) => ({
      id: s.id,
      prompt: s.prompt,
      options: [...s.options],
    }))
  }
  return base
}

const entries = SLUGS.map((slug) => ({
  slug,
  meta: readJson(path.join(CONTENT_DIR, `${slug}.meta.json`)),
  questions: {
    beginner: readJson(path.join(CONTENT_DIR, `${slug}.beginner.json`)),
    intermediate: readJson(path.join(CONTENT_DIR, `${slug}.intermediate.json`)),
    hard: readJson(path.join(CONTENT_DIR, `${slug}.hard.json`)),
  },
}))

const sampleLevelObj = (slug, lvl, unlocked = true) => ({
  level: lvl,
  question_count: entries.find((e) => e.slug === slug).questions[lvl].length,
  target_minutes: LEVEL_MINUTES[lvl],
  unlocked,
  best_score: lvl === 'beginner' ? 83 : null,
  last_attempt: lvl === 'beginner' ? isoOffset(-2) : null,
  risk: lvl === 'beginner' ? 'low' : 'medium',
  probability: lvl === 'beginner' ? 0.22 : 0.5,
  retention_estimate: lvl === 'beginner' ? 84 : 50,
  days_since_revision: lvl === 'beginner' ? 2 : null,
  risk_source: 'heuristic',
  next_review_at: isoOffset(3),
})

// 1. auth_login / auth_register
writeContract('auth_login', auth)
writeContract('auth_register', auth)

// 2. subjects
const seen = new Map()
for (const e of entries) {
  const name = e.meta.topic.subject
  const slug = name.toLowerCase().replace(/\s+/g, '-')
  if (!seen.has(slug)) seen.set(slug, { slug, name, description: `${name} curriculum track.` })
}
writeContract('subjects', { subjects: Array.from(seen.values()) })

// 3. topics
writeContract('topics', {
  topics: entries.map((e) => ({
    ...e.meta.topic,
    last_score: 83,
    levels: LEVELS.map((lvl) => sampleLevelObj(e.slug, lvl, lvl === 'beginner')),
  })),
})

// 4. topic_detail
const py = entries[0]
writeContract('topic_detail', {
  topic: py.meta.topic,
  real_world: py.meta.real_world,
  challenges: Object.fromEntries(
    LEVELS.map((lvl) => [lvl, (py.meta.challenges[lvl] || []).map((c) => ({ ...c, completed: false }))])
  ),
  materials: [
    { title: `${py.meta.topic.name} Quick Reference`, kind: 'reference', summary: py.meta.topic.description },
  ],
  practice_progress: {
    total: 6,
    completed: 1,
    by_level: Object.fromEntries(LEVELS.map((lvl) => [lvl, { completed: 0, total: 2 }])),
  },
  levels: LEVELS.map((lvl) => sampleLevelObj(py.slug, lvl, true)),
})

// 5. quiz_get (NO answers allowed!)
writeContract('quiz_get', {
  quiz_id: 'quiz-python-fundamentals-beginner',
  topic_id: 'python-fundamentals',
  topic_name: py.meta.topic.name,
  where_used: py.meta.topic.where_used,
  level: 'beginner',
  source: 'bank',
  multi_select_scoring: 'all-or-nothing',
  hints_allowed: null,
  questions: py.questions.beginner.map(stripAnswers),
})

// 6. quiz_submit & attempt
const submitSample = {
  attempt_id: 'att-sample-01',
  topic_id: 'python-fundamentals',
  topic_name: py.meta.topic.name,
  level: 'beginner',
  correct_answers: 5,
  total_questions: 6,
  accuracy: 83,
  hints_used_count: 0,
  review: [
    {
      id: py.questions.beginner[0].id,
      type: py.questions.beginner[0].type,
      prompt: py.questions.beginner[0].prompt,
      correct: true,
      your_answer: py.questions.beginner[0].correct_answer || '',
      correct_answer: py.questions.beginner[0].correct_answer || '',
      explanation: py.questions.beginner[0].explanation,
      real_world_takeaway: py.questions.beginner[0].real_world_takeaway,
      wrong_option_reasons: py.questions.beginner[0].wrong_option_reasons || {},
    },
  ],
  prediction: { risk: 'low', probability: 0.22, retention_estimate: 78 },
  previous_prediction: { risk: 'medium', probability: 0.45, retention_estimate: 55 },
  level_progress: 83,
  unlock_threshold: UNLOCK_THRESHOLD,
  unlocked_levels: ['intermediate'],
  next_level_recommendation: {
    recommended_level: 'intermediate',
    action: 'advance',
    reason: 'Rule-based recommendation: you met the 70% rule — try Intermediate next.',
  },
  real_world_highlights: py.meta.real_world.slice(0, 2),
}
writeContract('quiz_submit', submitSample)
writeContract('attempt', submitSample)

// 7. dashboard
writeContract('dashboard', {
  total_attempts: 9,
  average_accuracy: 71,
  overall_retention: 72,
  topics_at_risk: 2,
  total_study_minutes: 60,
  streak_days: 4,
  accuracy_trend: [{ date: 'Dec 19', accuracy: 83 }],
  topics: [
    {
      topic_id: 'python-fundamentals',
      name: py.meta.topic.name,
      risk: 'high',
      probability: 0.72,
      retention_estimate: 43,
      days_since_revision: 3,
    },
  ],
  mastery_matrix: [
    {
      topic_id: 'python-fundamentals',
      topic_name: py.meta.topic.name,
      level: 'beginner',
      accuracy: 83,
      risk: 'low',
      retention_estimate: 84,
      unlocked: true,
    },
  ],
  behaviour_insights: [
    { kind: 'warning', title: 'High forgetting risk', detail: 'Review soon.' },
  ],
})

// 8. prediction
writeContract('prediction', {
  topic_id: 'python-fundamentals',
  level: 'beginner',
  risk: 'low',
  probability: 0.22,
  retention_estimate: 78,
  retention_estimate_now: 0.78,
  stability_days: 12.5,
  next_review_at: isoOffset(4),
  risk_source: 'ml_blend',
  today_day: 2,
  curve: [{ day: 0, heuristic: 100, model: 95 }],
  feature_importance: [{ feature: 'Days since revision', weight: 0.31 }],
  data_source: 'Synthetic student histories only.',
})

// 9. plan
writeContract('plan', {
  streak_days: 4,
  streak_target: 7,
  items: [
    {
      id: 'plan-1',
      topic_id: 'python-fundamentals',
      topic_name: py.meta.topic.name,
      level: 'intermediate',
      due_date: isoOffset(0),
      minutes: 10,
      priority: 'Critical',
      risk: 'high',
    },
  ],
})

// 10. evaluation_model & evaluation_system
writeContract('evaluation_model', { available: true, ...metrics })
writeContract('evaluation_system', {
  status: 'ok',
  db_ok: true,
  llm_provider: 'gemini',
  gemini_model: 'gemini-2.5-flash',
  model_loaded: true,
  quiz_validation_summary: {
    total_seed_questions: 72,
    valid_questions: 72,
    invalid_questions: 0,
    duplicate_prompts: 0,
    single_correct_check_passed: true,
  },
})

console.log(`Contract snapshots written to ${OUT_DIR}`)
