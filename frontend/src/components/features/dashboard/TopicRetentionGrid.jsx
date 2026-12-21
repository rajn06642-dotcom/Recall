import { motion } from 'framer-motion'
import { useNavigate } from 'react-router-dom'
import { Clock, ArrowUpRight } from 'lucide-react'
import { fadeUp, stagger } from '../../../motion/variants'
import { formatRelativeDays } from '../../../utils/format'
import { RiskBadge } from '../../ui/Badge'
import { Card } from '../../ui/Card'
import { ProgressRing } from '../../ui/ProgressRing'

export function TopicRetentionGrid({ topics = [] }) {
  const navigate = useNavigate()

  return (
    <motion.div
      variants={stagger}
      initial="hidden"
      animate="visible"
      className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4"
    >
      {topics.map((topic) => (
        <motion.div key={topic.topic_id} variants={fadeUp}>
          <Card
            tone="analytic"
            hoverable
            onClick={() => navigate(`/retention?topic=${encodeURIComponent(topic.topic_id)}`)}
            className="p-4 h-full flex flex-col justify-between gap-4"
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault()
                navigate(`/retention?topic=${encodeURIComponent(topic.topic_id)}`)
              }
            }}
          >
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <h3 className="text-sm font-semibold text-[var(--text)] leading-snug line-clamp-2">
                  {topic.name}
                </h3>
                <div className="mt-2">
                  <RiskBadge risk={topic.risk} compact />
                </div>
              </div>
              <ProgressRing value={topic.retention_estimate} risk={topic.risk} size={64} strokeWidth={6} />
            </div>
            <div className="flex items-center justify-between text-xs text-[var(--text-muted)] pt-2 border-t border-[var(--border)]">
              <span className="inline-flex items-center gap-1.5">
                <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                {formatRelativeDays(topic.days_since_revision)}
              </span>
              <span className="inline-flex items-center gap-0.5 font-medium text-[var(--accent-cyan)]">
                Analyze
                <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
              </span>
            </div>
          </Card>
        </motion.div>
      ))}
    </motion.div>
  )
}
