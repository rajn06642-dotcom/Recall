import { motion } from 'framer-motion'
import { AlertTriangle, BrainCircuit, CheckCircle2, Flame, Target } from 'lucide-react'
import { fadeUp, stagger } from '../../../motion/variants'
import { AnimatedNumber } from '../../ui/AnimatedNumber'
import { Card } from '../../ui/Card'

export function StatCardsGrid({ dashboard }) {
  const stats = [
    {
      label: 'Overall Retention',
      value: dashboard.overall_retention,
      suffix: '%',
      icon: BrainCircuit,
      color: 'var(--accent-cyan)',
      hint: 'Estimated recall',
    },
    {
      label: 'Topics At Risk',
      value: dashboard.topics_at_risk,
      suffix: '',
      icon: AlertTriangle,
      color: 'var(--danger)',
      hint: 'Due for extra practice',
    },
    {
      label: 'Quiz Attempts',
      value: dashboard.total_attempts,
      suffix: '',
      icon: CheckCircle2,
      color: 'var(--accent-violet)',
      hint: 'Quizzes completed',
    },
    {
      label: 'Average Accuracy',
      value: dashboard.average_accuracy,
      suffix: '%',
      icon: Target,
      color: 'var(--success)',
      hint: `${dashboard.total_study_minutes ?? 0} study min logged`,
    },
    {
      label: 'Study Streak',
      value: dashboard.streak_days ?? 0,
      suffix: 'd',
      icon: Flame,
      color: 'var(--warning)',
      hint: 'Weekly goal of 7 days',
    },
  ]

  return (
    <motion.section
      variants={stagger}
      initial="hidden"
      animate="visible"
      aria-label="Key learning metrics"
      className="study-stats grid gap-4"
    >
      {stats.map((stat) => {
        const Icon = stat.icon
        return (
          <motion.div key={stat.label} variants={fadeUp}>
            <Card tone="analytic" hoverable className="p-5 h-full">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                    {stat.label}
                  </p>
                  {stat.textValue ? (
                    <p className="mt-2.5 text-2xl font-bold tracking-tight text-[var(--text)]">
                      {stat.textValue}
                    </p>
                  ) : (
                    <p className="mt-2.5 text-3xl font-bold tracking-tight text-[var(--text)]">
                      <AnimatedNumber value={stat.value} suffix={stat.suffix} />
                    </p>
                  )}
                </div>
                <div
                  className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-[var(--border)] bg-[var(--surface-2)]"
                  style={{ color: stat.color }}
                >
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </div>
              </div>
              <p className="mt-3 text-xs text-[var(--text-muted)]">{stat.hint}</p>
            </Card>
          </motion.div>
        )
      })}
    </motion.section>
  )
}
