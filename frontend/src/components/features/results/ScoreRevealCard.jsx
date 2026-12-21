import { Award, Trophy } from 'lucide-react'
import { AnimatedNumber } from '../../ui/AnimatedNumber'
import { Badge } from '../../ui/Badge'
import { Card } from '../../ui/Card'
import { Confetti } from '../../ui/Confetti'
import { LevelBadge } from '../../ui/LevelBadge'
import { ProgressRing } from '../../ui/ProgressRing'

export function ScoreRevealCard({ result }) {
  const accuracy = result.accuracy ?? 0
  const highScore = accuracy >= 80
  const ringColor =
    accuracy >= 80 ? 'var(--success)' : accuracy >= 50 ? 'var(--warning)' : 'var(--danger)'

  return (
    <Card tone="analytic" className="relative overflow-hidden p-6 sm:p-8 text-center">
      <Confetti active={highScore} />
      <div className="relative z-10 flex flex-col items-center">
        <div className="flex flex-wrap items-center justify-center gap-2">
          <Badge tone={highScore ? 'success' : 'cyan'} icon={highScore ? Trophy : Award}>
            {highScore ? 'Strong recall' : 'Session recorded'}
          </Badge>
          {result.level ? <LevelBadge level={result.level} /> : null}
        </div>
        <h1 className="mt-3 text-2xl sm:text-3xl font-bold tracking-tight text-[var(--text)]">
          {result.topic_name || 'Quiz Complete'}
        </h1>
        <p className="mt-1 text-sm text-[var(--text-muted)] tabular-nums">
          {result.correct_answers} of {result.total_questions} questions answered correctly
          {result.hints_used_count ? ` · ${result.hints_used_count} hint(s) viewed` : ''}
        </p>

        <div className="mt-6">
          <ProgressRing
            value={accuracy}
            size={140}
            strokeWidth={11}
            color={ringColor}
            label={
              <span className="text-3xl font-bold tabular-nums text-[var(--text)]">
                <AnimatedNumber value={accuracy} suffix="%" duration={1.0} />
              </span>
            }
          />
        </div>
      </div>
    </Card>
  )
}
