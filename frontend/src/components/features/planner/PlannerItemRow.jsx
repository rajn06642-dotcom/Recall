import { motion, useReducedMotion } from 'framer-motion'
import { Calendar, Check, Clock, Play } from 'lucide-react'
import { formatDueLabel } from '../../../utils/format'
import { springSnappy } from '../../../motion/variants'
import { Badge, RiskBadge } from '../../ui/Badge'
import { Button } from '../../ui/Button'
import { LevelBadge } from '../../ui/LevelBadge'

export function PlannerItemRow({ item, completing = false, onStart, onDone }) {
  const prefersReduced = useReducedMotion()

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={
        prefersReduced
          ? { opacity: 0 }
          : { opacity: 0, x: 24, height: 0, marginBottom: 0, paddingTop: 0, paddingBottom: 0 }
      }
      transition={prefersReduced ? { duration: 0.1 } : springSnappy}
      className="glass-card rounded-2xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4 overflow-hidden"
    >
      <div className="min-w-0 space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-sm sm:text-base font-semibold text-[var(--text)]">
            {item.topic_name}
          </h3>
          {item.level ? <LevelBadge level={item.level} short /> : null}
          <RiskBadge risk={item.risk} compact />
          <Badge tone={item.priority === 'Critical' ? 'danger' : item.priority === 'High' ? 'warning' : 'neutral'}>
            {item.priority}
          </Badge>
        </div>
        <div className="flex flex-wrap items-center gap-4 text-xs text-[var(--text-muted)]">
          <span className="inline-flex items-center gap-1.5">
            <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
            {formatDueLabel(item.due_date)}
          </span>
          <span className="inline-flex items-center gap-1.5 tabular-nums">
            <Clock className="h-3.5 w-3.5" aria-hidden="true" />
            {item.minutes} min estimate
          </span>
        </div>
      </div>

      <div className="flex items-center gap-2 shrink-0">
        <Button variant="secondary" size="sm" onClick={() => onStart(item.topic_id, item.level)}>
          <Play className="h-3.5 w-3.5" aria-hidden="true" />
          Start
        </Button>
        <Button
          variant="primary"
          size="sm"
          loading={completing}
          onClick={() => onDone(item.id)}
        >
          {!completing ? <Check className="h-3.5 w-3.5" aria-hidden="true" /> : null}
          Done
        </Button>
      </div>
    </motion.div>
  )
}
