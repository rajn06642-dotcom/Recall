import pyMeta from '../mocks/content/python-fundamentals.meta.json'
import pyBeg from '../mocks/content/python-fundamentals.beginner.json'
import pyInt from '../mocks/content/python-fundamentals.intermediate.json'
import pyHard from '../mocks/content/python-fundamentals.hard.json'

import pdMeta from '../mocks/content/pandas-analysis.meta.json'
import pdBeg from '../mocks/content/pandas-analysis.beginner.json'
import pdInt from '../mocks/content/pandas-analysis.intermediate.json'
import pdHard from '../mocks/content/pandas-analysis.hard.json'

import mlMeta from '../mocks/content/ml-basics.meta.json'
import mlBeg from '../mocks/content/ml-basics.beginner.json'
import mlInt from '../mocks/content/ml-basics.intermediate.json'
import mlHard from '../mocks/content/ml-basics.hard.json'

import sqlMeta from '../mocks/content/sql-applications.meta.json'
import sqlBeg from '../mocks/content/sql-applications.beginner.json'
import sqlInt from '../mocks/content/sql-applications.intermediate.json'
import sqlHard from '../mocks/content/sql-applications.hard.json'

const CONTENT_REGISTRY = {
  'python-fundamentals': {
    meta: pyMeta,
    questions: { beginner: pyBeg, intermediate: pyInt, hard: pyHard },
  },
  'pandas-analysis': {
    meta: pdMeta,
    questions: { beginner: pdBeg, intermediate: pdInt, hard: pdHard },
  },
  'ml-basics': {
    meta: mlMeta,
    questions: { beginner: mlBeg, intermediate: mlInt, hard: mlHard },
  },
  'sql-applications': {
    meta: sqlMeta,
    questions: { beginner: sqlBeg, intermediate: sqlInt, hard: sqlHard },
  },
}

export const TOPIC_IDS = Object.keys(CONTENT_REGISTRY)

export function getTopicEntry(topicId) {
  return CONTENT_REGISTRY[topicId] || null
}

export function getAllTopicEntries() {
  return TOPIC_IDS.map((id) => CONTENT_REGISTRY[id])
}

/**
 * Strips answers, explanations, and wrong-option notes before returning
 * quiz payloads to the UI — mirroring the real backend contract.
 */
function stripAnswersFromQuestion(q) {
  const base = {
    id: q.id,
    type: q.type,
    level: q.level,
    prompt: q.prompt,
    tags: q.tags || [],
  }
  if (q.scenario) base.scenario = { ...q.scenario }
  if (q.code) base.code = { ...q.code }
  if (q.hint) base.hint = q.hint
  if (q.options) base.options = [...q.options]
  if (q.sub_questions) {
    base.sub_questions = q.sub_questions.map((sub) => ({
      id: sub.id,
      prompt: sub.prompt,
      options: [...sub.options],
    }))
  }
  return base
}

export function getPublicQuizQuestions(topicId, level = 'beginner', count = 6) {
  const entry = getTopicEntry(topicId)
  if (!entry) return null
  const list = entry.questions[level] || []
  return list.slice(0, count).map(stripAnswersFromQuestion)
}

export function getRawLevelQuestions(topicId, level = 'beginner') {
  const entry = getTopicEntry(topicId)
  if (!entry) return null
  return entry.questions[level] || []
}
