import { motion, useReducedMotion } from 'framer-motion'
import { Lock } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { LEVEL_ORDER, LEVELS } from '../../../config/levels'
import { easeOutCalm } from '../../../motion/variants'
import { getRiskMeta } from '../../../utils/risk'
import { Card } from '../../ui/Card'
import { LevelBadge } from '../../ui/LevelBadge'
import { Tabs } from '../../ui/Tabs'
import { Tooltip } from '../../ui/Tooltip'

const FILTER_TABS = [
  { id: 'all', label: 'All levels' },
  { id: 'beginner', label: 'B · Beginner' },
  { id: 'intermediate', label: 'I · Intermediate' },
  { id: 'hard', label: 'H · Hard' },
]

export function MasteryMatrix({ matrix = [], levelFilter = 'all', onFilterChange }) {
  const navigate = useNavigate()
  const prefersReduced = useReducedMotion()

  const visibleLevels = levelFilter === 'all' ? LEVEL_ORDER : [levelFilter]
  const topicIds = Array.from(new Set(matrix.map((m) => m.topic_id)))
  const lookup = {}
  for (const row of matrix) {
    if (!lookup[row.topic_id]) lookup[row.topic_id] = { name: row.topic_name, cells: {} }
    lookup[row.topic_id].cells[row.level] = row
  }

  return (
    <Card tone="analytic" className="p-5 sm:p-6 space-y-5">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-[var(--text)]">
            Topic × Level mastery matrix
          </h2>
          <p className="text-xs text-[var(--text-muted)]">
            Click any cell to open that topic and level. Risk colors are always paired with labels.
          </p>
        </div>
        <Tabs
          items={FILTER_TABS}
          activeId={levelFilter}
          onChange={onFilterChange}
          layoutId="dashboard-level-filter"
          size="sm"
        />
      </div>

      <div className="overflow-x-auto pb-1">
        <table className="w-full min-w-[460px] border-separate border-spacing-2">
          <thead>
            <tr>
              <th className="text-left text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)] px-2 pb-1">
                Topic
              </th>
              {visibleLevels.map((lvl) => (
                <th key={lvl} className="text-center pb-1">
                  <LevelBadge level={lvl} />
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {topicIds.map((topicId, rIdx) => {
              const row = lookup[topicId]
              return (
                <tr key={topicId}>
                  <td className="px-2 py-2 align-middle">
                    <button
                      type="button"
                      onClick={() => navigate(`/topics/${encodeURIComponent(topicId)}`)}
                      className="text-left text-sm font-medium text-[var(--text)] hover:text-[var(--accent-cyan)] transition-colors cursor-pointer"
                    >
                      {row.name}
                    </button>
                  </td>
                  {visibleLevels.map((lvl, cIdx) => {
                    const cell = row.cells[lvl]
                    if (!cell) return <td key={lvl} />
                    const riskMeta = getRiskMeta(cell.risk)
                    const tip = !cell.unlocked
                      ? `${row.name} · ${LEVELS[lvl].label}: Locked`
                      : cell.accuracy !== null
                        ? `${row.name} · ${LEVELS[lvl].label}: ${cell.accuracy}% best, ${cell.retention_estimate}% est. retention (${riskMeta.label})`
                        : `${row.name} · ${LEVELS[lvl].label}: Unlocked, not attempted yet`

                    return (
                      <td key={lvl} className="w-[150px] sm:w-[190px]">
                        <Tooltip content={tip} className="block w-full">
                          <motion.button
                            type="button"
                            initial={prefersReduced ? { opacity: 1, scale: 1 } : { opacity: 0, scale: 0.92 }}
                            animate={{ opacity: 1, scale: 1 }}
                            transition={{
                              duration: prefersReduced ? 0 : 0.28,
                              delay: prefersReduced ? 0 : (rIdx + cIdx) * 0.05,
                              ease: easeOutCalm,
                            }}
                            onClick={() =>
                              navigate(`/topics/${encodeURIComponent(topicId)}?level=${lvl}`)
                            }
                            className="w-full rounded-xl border px-3 py-2.5 text-center transition-transform hover:-translate-y-0.5 cursor-pointer"
                            style={{
                              backgroundColor: !cell.unlocked
                                ? 'var(--surface-2)'
                                : cell.accuracy === null
                                  ? 'var(--surface-2)'
                                  : riskMeta.softBg,
                              borderColor: !cell.unlocked
                                ? 'var(--border)'
                                : cell.accuracy === null
                                  ? 'var(--border-strong)'
                                  : riskMeta.color,
                            }}
                          >
                            {!cell.unlocked ? (
                              <span className="inline-flex items-center justify-center gap-1 text-xs text-[var(--text-muted)]">
                                <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                                Locked
                              </span>
                            ) : cell.accuracy !== null ? (
                              <div className="space-y-0.5">
                                <p className="text-sm font-bold tabular-nums text-[var(--text)]">
                                  {cell.accuracy}%
                                </p>
                                <p
                                  className="text-[10px] font-semibold uppercase tracking-wider"
                                  style={{ color: riskMeta.color }}
                                >
                                  {riskMeta.shortLabel} risk
                                </p>
                              </div>
                            ) : (
                              <span className="text-xs font-medium text-[var(--text-muted)]">
                                Ready
                              </span>
                            )}
                          </motion.button>
                        </Tooltip>
                      </td>
                    )
                  })}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </Card>
  )
}
