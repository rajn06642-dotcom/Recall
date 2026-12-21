import { useState } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import { Calendar, Clock, Lock, Play, Sparkles } from 'lucide-react'
import { getLevelMeta, getUnlockReason } from '../../../config/levels'
import { fadeUp, springSnappy, stagger } from '../../../motion/variants'
import { formatShortDate } from '../../../utils/format'
import { Badge, RiskBadge } from '../../ui/Badge'
import { Button } from '../../ui/Button'
import { LevelBadge } from '../../ui/LevelBadge'
import { Tooltip } from '../../ui/Tooltip'

export function LevelSelector({
  levels = [],
  selectedLevel,
  recommended,
  questionCount = 6,
  onSelect,
  onStartQuiz,
}) {
  const prefersReduced = useReducedMotion()
  const [shakingId, setShakingId] = useState(null)

  const handleCardClick = (levelStat) => {
    if (!levelStat.unlocked) {
      setShakingId(levelStat.level)
      window.setTimeout(() => setShakingId(null), 400)
      return
    }
    onSelect(levelStat.level)
  }

  return (
    <section aria-labelledby="level-selector-heading" className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 id="level-selector-heading" className="text-lg font-semibold text-[var(--text)]">
            Choose your level
          </h2>
          {recommended ? (
            <p className="text-xs text-[var(--text-muted)] mt-0.5">{recommended.reason}</p>
          ) : null}
        </div>
      </div>

      <motion.div
        variants={stagger}
        initial="hidden"
        animate="visible"
        className="grid grid-cols-1 lg:grid-cols-3 gap-4"
      >
        {levels.map((stat) => {
          const meta = getLevelMeta(stat.level)
          const isSelected = selectedLevel === stat.level
          const isRecommended = recommended?.level === stat.level
          const isLocked = !stat.unlocked
          const lockTip = isLocked ? getUnlockReason(stat.level) : null

          const cardInner = (
            <motion.div
              variants={fadeUp}
              whileHover={prefersReduced || isLocked ? undefined : { y: -3 }}
              className={`relative h-full glass-card rounded-2xl p-5 flex flex-col justify-between gap-4 cursor-pointer transition-opacity ${
                isLocked ? 'opacity-75' : ''
              } ${shakingId === stat.level && !prefersReduced ? 'locked-shake' : ''}`}
              style={{ borderColor: isSelected ? meta.colorVar : undefined }}
              onClick={() => handleCardClick(stat)}
              role="button"
              tabIndex={0}
              aria-pressed={isSelected}
              aria-disabled={isLocked}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault()
                  handleCardClick(stat)
                }
              }}
            >
              {isSelected && !isLocked ? (
                <motion.span
                  layoutId="selected-level-outline"
                  transition={prefersReduced ? { duration: 0 } : springSnappy}
                  className="pointer-events-none absolute -inset-px rounded-2xl border-2"
                  style={{ borderColor: meta.colorVar }}
                  aria-hidden="true"
                />
              ) : null}

              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <LevelBadge level={stat.level} />
                  <div className="flex items-center gap-1.5">
                    {isRecommended ? (
                      <Badge tone="violet">Recommended</Badge>
                    ) : null}
                    {isLocked ? (
                      <Badge tone="neutral" icon={Lock}>
                        Locked
                      </Badge>
                    ) : null}
                  </div>
                </div>

                <div>
                  <p className="text-sm font-semibold text-[var(--text)]">{meta.intent}</p>
                  <p className="mt-1 text-xs text-[var(--text-muted)] leading-relaxed">
                    {meta.summary}
                  </p>
                </div>

                <div className="grid grid-cols-2 gap-2 text-xs pt-1">
                  <div className="rounded-xl bg-[var(--surface-2)]/70 border border-[var(--border)] px-3 py-2">
                    <p className="text-[10px] uppercase tracking-wider text-[var(--text-muted)]">Questions</p>
                    <p className="font-semibold tabular-nums text-[var(--text)] mt-0.5">
                      {questionCount} AI items
                    </p>
                  </div>
                  <div className="rounded-xl bg-[var(--surface-2)]/70 border border-[var(--border)] px-3 py-2">
                    <p className="text-[10px] uppercase tracking-wider text-[var(--text-muted)]">Target time</p>
                    <p className="font-semibold tabular-nums text-[var(--text)] mt-0.5 inline-flex items-center gap-1">
                      <Clock className="h-3 w-3 text-[var(--text-muted)]" aria-hidden="true" />
                      {meta.targetMinutes}
                    </p>
                  </div>
                </div>
              </div>

              <div className="space-y-3 pt-3 border-t border-[var(--border)]">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="tabular-nums text-[var(--text-muted)]">
                    Best:{' '}
                    <strong className="text-[var(--text)]">
                      {stat.best_score !== null ? `${stat.best_score}%` : '—'}
                    </strong>
                  </span>
                  {stat.last_attempt ? (
                    <span className="inline-flex items-center gap-1 text-[var(--text-muted)]">
                      <Calendar className="h-3 w-3" aria-hidden="true" />
                      {formatShortDate(stat.last_attempt)}
                    </span>
                  ) : (
                    <span className="text-[var(--text-muted)]">Not tried yet</span>
                  )}
                </div>

                <div className="flex items-center justify-between gap-2">
                  <RiskBadge risk={stat.risk} compact />
                  <Button
                    size="sm"
                    variant={isLocked ? 'secondary' : 'primary'}
                    disabled={isLocked}
                    onClick={(e) => {
                      e.stopPropagation()
                      if (!isLocked) onStartQuiz(stat.level)
                    }}
                  >
                    <Play className="h-3.5 w-3.5" aria-hidden="true" />
                    {isLocked ? 'Why locked?' : `Start ${meta.label}`}
                  </Button>
                </div>
              </div>
            </motion.div>
          )

          return isLocked ? (
            <Tooltip key={stat.level} content={lockTip} className="block w-full">
              {cardInner}
            </Tooltip>
          ) : (
            <div key={stat.level}>{cardInner}</div>
          )
        })}
      </motion.div>
    </section>
  )
}
