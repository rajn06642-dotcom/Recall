import { useState } from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import { Briefcase, CheckCircle2, ChevronDown, XCircle } from 'lucide-react'
import { easeOutCalm } from '../../../motion/variants'
import { Card } from '../../ui/Card'

function formatAnswerDisplay(ans) {
  if (Array.isArray(ans)) return ans.length ? ans.join(' · ') : 'None selected'
  return ans || 'No answer'
}

export function ReviewAccordion({ review = [], defaultExpandAll = false }) {
  const prefersReduced = useReducedMotion()
  const [openIds, setOpenIds] = useState(() => {
    if (defaultExpandAll) return new Set(review.map((r) => r.id))
    const first = review.find((r) => !r.correct)?.id || review[0]?.id
    return first ? new Set([first]) : new Set()
  })
  const [wrongOpen, setWrongOpen] = useState({})
  const allOpen = review.length > 0 && review.every((r) => openIds.has(r.id))

  const toggleItem = (id) => {
    setOpenIds((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const toggleAll = () => {
    if (allOpen) setOpenIds(new Set())
    else setOpenIds(new Set(review.map((r) => r.id)))
  }

  return (
    <div className="space-y-3">
      {review.length > 1 ? (
        <div className="flex justify-end">
          <button
            type="button"
            onClick={toggleAll}
            className="text-xs font-medium text-[var(--moss)] hover:underline cursor-pointer"
          >
            {allOpen ? 'Collapse all' : 'Expand all answers'}
          </button>
        </div>
      ) : null}
      {review.map((item, idx) => {
        const isOpen = openIds.has(item.id)
        const wrongEntries = Object.entries(item.wrong_option_reasons || {})
        return (
          <Card key={item.id} spotlight={false} className="overflow-hidden">
            <button
              type="button"
              onClick={() => toggleItem(item.id)}
              aria-expanded={isOpen}
              className="w-full p-4 sm:p-5 flex items-start justify-between gap-4 text-left cursor-pointer"
            >
              <div className="flex items-start gap-3 min-w-0">
                {item.correct ? (
                  <CheckCircle2 className="h-5 w-5 text-[var(--success)] shrink-0 mt-0.5" aria-hidden="true" />
                ) : (
                  <XCircle className="h-5 w-5 text-[var(--danger)] shrink-0 mt-0.5" aria-hidden="true" />
                )}
                <div className="min-w-0">
                  <p className="text-xs font-medium text-[var(--text-muted)]">
                    Question {idx + 1} · {item.correct ? 'Correct' : 'Needs review'}
                  </p>
                  <p className="mt-1 text-sm font-medium text-[var(--text)]">
                    {item.prompt || item.question || `Review item ${idx + 1}`}
                  </p>
                </div>
              </div>
              <motion.span
                animate={{ rotate: isOpen ? 180 : 0 }}
                transition={{ duration: prefersReduced ? 0 : 0.2 }}
                className="text-[var(--text-muted)] shrink-0 mt-1"
              >
                <ChevronDown className="h-4 w-4" aria-hidden="true" />
              </motion.span>
            </button>

            <AnimatePresence initial={false}>
              {isOpen ? (
                <motion.div
                  initial={prefersReduced ? { opacity: 0 } : { opacity: 0, height: 0 }}
                  animate={prefersReduced ? { opacity: 1 } : { opacity: 1, height: 'auto' }}
                  exit={prefersReduced ? { opacity: 0 } : { opacity: 0, height: 0 }}
                  transition={{ duration: prefersReduced ? 0.1 : 0.24, ease: easeOutCalm }}
                  className="overflow-hidden"
                >
                  <div className="px-4 sm:px-5 pb-5 pt-2 border-t border-[var(--border)] space-y-3 text-sm">
                    {item.sub_reviews?.length ? (
                      <div className="space-y-2">
                        {item.sub_reviews.map((sub, sIdx) => (
                          <div
                            key={sub.id}
                            className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/60 p-3 text-xs space-y-1"
                          >
                            <p className="font-semibold text-[var(--text)]">
                              Part {sIdx + 1}: {sub.prompt}
                            </p>
                            <p style={{ color: sub.correct ? 'var(--success)' : 'var(--danger)' }}>
                              Yours: {sub.your_answer || 'No answer'}
                            </p>
                            <p className="text-[var(--text)]">Expected: {sub.correct_answer}</p>
                            <p className="text-[var(--text-muted)]">{sub.explanation}</p>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        <div className="rounded-xl bg-[var(--surface-2)]/70 border border-[var(--border)] p-3">
                          <p className="text-[11px] font-medium uppercase tracking-wider text-[var(--text-muted)]">
                            Your answer
                          </p>
                          <p
                            className="mt-1 text-xs sm:text-sm font-medium"
                            style={{ color: item.correct ? 'var(--success)' : 'var(--danger)' }}
                          >
                            {formatAnswerDisplay(item.your_answer)}
                          </p>
                        </div>
                        <div className="rounded-xl bg-[var(--success-soft)] border border-[var(--success)]/25 p-3">
                          <p className="text-[11px] font-medium uppercase tracking-wider text-[var(--success)]">
                            Correct answer
                          </p>
                          <p className="mt-1 text-xs sm:text-sm font-medium text-[var(--text)]">
                            {formatAnswerDisplay(item.correct_answer)}
                          </p>
                        </div>
                      </div>
                    )}

                    {item.explanation ? (
                      <p className="text-xs sm:text-sm text-[var(--text-muted)] leading-relaxed">
                        {item.explanation}
                      </p>
                    ) : null}

                    {item.real_world_takeaway ? (
                      <div className="flex items-start gap-2 rounded-xl border border-[var(--accent-cyan)]/25 bg-[var(--accent-cyan-soft)] p-3 text-xs text-[var(--text)]">
                        <Briefcase className="h-4 w-4 text-[var(--accent-cyan)] shrink-0 mt-0.5" aria-hidden="true" />
                        <span>
                          <strong className="text-[var(--accent-cyan)]">Real-world takeaway:</strong>{' '}
                          {item.real_world_takeaway}
                        </span>
                      </div>
                    ) : null}

                    {wrongEntries.length > 0 ? (
                      <div>
                        <button
                          type="button"
                          onClick={() =>
                            setWrongOpen((p) => ({ ...p, [item.id]: !p[item.id] }))
                          }
                          className="text-xs font-medium text-[var(--accent-cyan)] hover:underline cursor-pointer"
                        >
                          {wrongOpen[item.id]
                            ? 'Hide why the other options are wrong'
                            : 'Why the other options are wrong'}
                        </button>
                        {wrongOpen[item.id] ? (
                          <ul className="mt-2 space-y-1.5 text-xs text-[var(--text-muted)] list-disc pl-4">
                            {wrongEntries.map(([opt, reason]) => (
                              <li key={opt}>
                                <strong className="text-[var(--text)]">{opt}:</strong> {reason}
                              </li>
                            ))}
                          </ul>
                        ) : null}
                      </div>
                    ) : null}
                  </div>
                </motion.div>
              ) : null}
            </AnimatePresence>
          </Card>
        )
      })}
    </div>
  )
}
