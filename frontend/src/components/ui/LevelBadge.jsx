import { Award, Flame, Lock, Sprout } from 'lucide-react'
import { getLevelMeta, getUnlockReason } from '../../config/levels'
import { ProgressRing } from './ProgressRing'
import { Tooltip } from './Tooltip'

const LEVEL_ICONS = {
  beginner: Sprout,
  intermediate: Flame,
  hard: Award,
}

export function LevelBadge({ level = 'beginner', short = false, className = '' }) {
  const meta = getLevelMeta(level)
  const Icon = LEVEL_ICONS[meta.id] || Sprout

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${className}`}
      style={{
        color: meta.colorVar,
        backgroundColor: meta.softVar,
        borderColor: meta.borderVar,
      }}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{short ? meta.shortLabel : meta.label}</span>
    </span>
  )
}

export function MiniLevelChip({ levelStat }) {
  const meta = getLevelMeta(levelStat.level)
  const score = levelStat.best_score
  const unlocked = Boolean(levelStat.unlocked)
  const tip = unlocked
    ? `${meta.label}: ${score !== null ? `${score}% best` : 'Not attempted yet'}`
    : getUnlockReason(meta.id)

  return (
    <Tooltip content={tip}>
      <div
        className="inline-flex items-center gap-1.5 rounded-xl border px-2 py-1 text-[11px] font-semibold"
        style={{
          color: unlocked ? meta.colorVar : 'var(--text-muted)',
          backgroundColor: unlocked ? meta.softVar : 'var(--surface-2)',
          borderColor: unlocked ? meta.borderVar : 'var(--border)',
        }}
        aria-label={tip}
      >
        {unlocked ? (
          <ProgressRing
            value={score ?? 0}
            size={20}
            strokeWidth={2.5}
            color={meta.colorVar}
            showLabel={false}
          />
        ) : (
          <Lock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        )}
        <span>{meta.shortLabel}</span>
      </div>
    </Tooltip>
  )
}
