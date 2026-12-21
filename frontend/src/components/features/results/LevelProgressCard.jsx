import { motion, useReducedMotion } from 'framer-motion'
import { ArrowRight, Compass } from 'lucide-react'
import { getLevelMeta, getUnlockThreshold } from '../../../config/levels'
import { easeOutCalm } from '../../../motion/variants'
import { Badge } from '../../ui/Badge'
import { Button } from '../../ui/Button'
import { Card } from '../../ui/Card'
import { LevelBadge } from '../../ui/LevelBadge'

export function LevelProgressCard({
  level = 'beginner',
  progress = 0,
  threshold,
  recommendation,
  onGoToLevel,
}) {
  const prefersReduced = useReducedMotion()
  const meta = getLevelMeta(level)
  const resolvedThreshold = threshold ?? getUnlockThreshold(level)
  const recLevel = recommendation?.recommended_level

  return (
    <Card className="p-5 sm:p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Compass className="h-5 w-5 text-[var(--accent-cyan)]" aria-hidden="true" />
          <h2 className="text-base font-semibold text-[var(--text)]">Level progress</h2>
        </div>
        <div className="flex items-center gap-2">
          <LevelBadge level={level} />
          <Badge tone="neutral">
            Rule: {level === 'beginner' ? `>${resolvedThreshold}%` : `${resolvedThreshold}%`} {level === 'hard' ? 'mastery' : 'unlock'}
          </Badge>
        </div>
      </div>

      <div className="space-y-1.5">
        <div className="flex items-center justify-between text-xs">
          <span className="text-[var(--text-muted)]">Best score on {meta.label}</span>
          <span className="font-semibold tabular-nums text-[var(--text)]">{progress}%</span>
        </div>
        <div className="relative h-3 w-full rounded-full bg-[var(--surface-2)] overflow-hidden">
          <motion.div
            className="h-full w-full rounded-full"
            style={{ transformOrigin: '0% 50%', backgroundColor: meta.colorVar }}
            initial={prefersReduced ? { scaleX: progress / 100 } : { scaleX: 0 }}
            animate={{ scaleX: Math.min(1, progress / 100) }}
            transition={{ duration: prefersReduced ? 0 : 0.7, ease: easeOutCalm }}
          />
          <span
            className="absolute top-0 bottom-0 w-0.5 bg-[var(--text)]/70"
            style={{ left: `${resolvedThreshold}%` }}
            title={`Unlock rule threshold: ${resolvedThreshold}%`}
            aria-hidden="true"
          />
        </div>
      </div>

      {recommendation ? (
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/70 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="space-y-1">
            <Badge tone="violet">Rule-based recommendation</Badge>
            <p className="text-xs sm:text-sm text-[var(--text)]">{recommendation.reason}</p>
          </div>
          {recLevel ? (
            <Button
              size="sm"
              className="shrink-0 self-start sm:self-center"
              onClick={() => onGoToLevel(recLevel)}
            >
              Open {getLevelMeta(recLevel).label}
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          ) : null}
        </div>
      ) : null}
    </Card>
  )
}
