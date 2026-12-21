export const LEVEL_ORDER = ['beginner', 'intermediate', 'hard']

export const UNLOCK_THRESHOLD = 70
export const LEVEL_UNLOCK_THRESHOLDS = {
  beginner: 50,      // strictly > 50% required to unlock Intermediate
  intermediate: 70,  // >= 70% required to unlock Hard
  hard: 80,          // >= 80% mastery benchmark at Hard/Advanced
}

export function getUnlockThreshold(level) {
  return LEVEL_UNLOCK_THRESHOLDS[level] ?? UNLOCK_THRESHOLD
}

export function meetsUnlockRule(level, score) {
  if (score === null || score === undefined) return false
  if (level === 'beginner') return Number(score) > 50
  return Number(score) >= getUnlockThreshold(level)
}

export const MULTI_SELECT_SCORING = 'all-or-nothing'

export const LEVELS = {
  beginner: {
    id: 'beginner',
    label: 'Beginner',
    shortLabel: 'B',
    intent: 'Recognise and recall',
    summary: 'Definitions, syntax, simple examples, and single-concept checks.',
    targetMinutes: '5 to 8 min',
    targetMinutesValue: 6,
    questionCount: 6,
    hintsAllowed: Infinity,
    hintLabel: 'Hints available (recorded, no penalty)',
    timerHintSeconds: 60,
    colorVar: 'var(--level-beginner)',
    softVar: 'var(--level-beginner-soft)',
    borderVar: 'var(--level-beginner-border)',
  },
  intermediate: {
    id: 'intermediate',
    label: 'Intermediate',
    shortLabel: 'I',
    intent: 'Apply and combine',
    summary: 'Short realistic scenarios, code output prediction, small bug fixes, and paired concepts.',
    targetMinutes: '8 to 12 min',
    targetMinutesValue: 10,
    questionCount: 6,
    hintsAllowed: 1,
    hintLabel: '1 hint allowed (recorded, no penalty)',
    timerHintSeconds: 90,
    colorVar: 'var(--level-intermediate)',
    softVar: 'var(--level-intermediate-soft)',
    borderVar: 'var(--level-intermediate-border)',
  },
  hard: {
    id: 'hard',
    label: 'Hard',
    shortLabel: 'H',
    intent: 'Analyse and design',
    summary: 'Multi-step cases, trade-off decisions, subtle bugs, performance reasoning, and multi-select checks.',
    targetMinutes: '12 to 18 min',
    targetMinutesValue: 15,
    questionCount: 6,
    hintsAllowed: 0,
    hintLabel: 'No hints at Hard level',
    timerHintSeconds: 120,
    colorVar: 'var(--level-hard)',
    softVar: 'var(--level-hard-soft)',
    borderVar: 'var(--level-hard-border)',
  },
}

export function getLevelMeta(level) {
  const key = String(level || 'beginner').toLowerCase()
  return LEVELS[key] || LEVELS.beginner
}

export function getPreviousLevel(level) {
  const idx = LEVEL_ORDER.indexOf(level)
  return idx > 0 ? LEVEL_ORDER[idx - 1] : null
}

export function getNextLevel(level) {
  const idx = LEVEL_ORDER.indexOf(level)
  return idx >= 0 && idx < LEVEL_ORDER.length - 1 ? LEVEL_ORDER[idx + 1] : null
}

export function getUnlockReason(level) {
  const prev = getPreviousLevel(level)
  if (!prev) return ''
  const threshold = getUnlockThreshold(prev)
  const requirement = prev === 'beginner' ? `above ${threshold}%` : `${threshold}% or higher`
  return `Unlock rule: score ${requirement} on a ${LEVELS[prev].label} attempt.`
}

/**
 * Rule-based recommendation (not ML output):
 * - If risk for the current level is High -> revise that level first.
 * - If score >= UNLOCK_THRESHOLD and a next level exists -> suggest next level.
 * - Otherwise -> repeat the current level.
 */
export function getRecommendedLevelFromState(levelStatsList = []) {
  const byId = Object.fromEntries(levelStatsList.map((l) => [l.level, l]))

  // Check highest unlocked level with high risk first
  for (let i = LEVEL_ORDER.length - 1; i >= 0; i -= 1) {
    const id = LEVEL_ORDER[i]
    const stat = byId[id]
    if (stat?.unlocked && stat.risk === 'high' && stat.best_score !== null) {
      return {
        level: id,
        reason: `Rule-based recommendation: ${LEVELS[id].label} risk is High, so revise it first.`,
        action: 'revise',
      }
    }
  }

  for (const id of LEVEL_ORDER) {
    const stat = byId[id]
    if (!stat) continue
    const threshold = getUnlockThreshold(id)
    const ruleLabel = id === 'beginner' ? `above ${threshold}%` : `${threshold}%`
    if (stat.best_score === null || !meetsUnlockRule(id, stat.best_score)) {
      return {
        level: id,
        reason:
          stat.best_score === null
            ? `Rule-based recommendation: start at ${LEVELS[id].label} to establish your baseline.`
            : `Rule-based recommendation: repeat ${LEVELS[id].label} to reach the ${ruleLabel} unlock rule.`,
        action: stat.best_score === null ? 'start' : 'repeat',
      }
    }
  }

  return {
    level: 'hard',
    reason: 'Rule-based recommendation: maintain mastery with Hard case studies (80% target).',
    action: 'maintain',
  }
}

export function getNextLevelRecommendation(currentLevel, accuracy, risk) {
  if (risk === 'high') {
    return {
      recommended_level: currentLevel,
      action: 'revise',
      reason: `Rule-based recommendation: forgetting risk for ${LEVELS[currentLevel].label} is High — revise this level first.`,
    }
  }
  const next = getNextLevel(currentLevel)
  const threshold = getUnlockThreshold(currentLevel)
  const ruleLabel = currentLevel === 'beginner' ? `above ${threshold}%` : `${threshold}% or higher`
  const passed = meetsUnlockRule(currentLevel, accuracy)
  if (passed && next) {
    return {
      recommended_level: next,
      action: 'advance',
      reason: `Rule-based recommendation: you scored ${ruleLabel} — try ${LEVELS[next].label} next.`,
    }
  }
  if (!passed) {
    return {
      recommended_level: currentLevel,
      action: 'repeat',
      reason: `Rule-based recommendation: score needs ${ruleLabel} — repeat ${LEVELS[currentLevel].label} before advancing.`,
    }
  }
  return {
    recommended_level: 'hard',
    action: 'maintain',
    reason: 'Rule-based recommendation: all levels met the unlock rule — review Hard cases periodically.',
  }
}

export function computeQuizScore(reviewItems = []) {
  const total = reviewItems.length
  const correct = reviewItems.filter((item) => item.correct).length
  const accuracy = total > 0 ? Math.round((correct / total) * 100) : 0
  return { correct, total, accuracy }
}
