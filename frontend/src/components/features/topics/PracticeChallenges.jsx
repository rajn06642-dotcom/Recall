import { useState } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import { Check, Clock, Code2, RotateCcw } from 'lucide-react'
import { getLevelMeta } from '../../../config/levels'
import { springSnappy } from '../../../motion/variants'
import { Badge } from '../../ui/Badge'
import { Button } from '../../ui/Button'
import { Card } from '../../ui/Card'
import { Confetti } from '../../ui/Confetti'
import { LevelBadge } from '../../ui/LevelBadge'

export function PracticeChallenges({
  level = 'beginner',
  challenges = [],
  progress = { completed: 0, total: 0 },
  onToggleComplete,
}) {
  const prefersReduced = useReducedMotion()
  const [burstId, setBurstId] = useState(null)
  const [busyId, setBusyId] = useState(null)
  const [drafts, setDrafts] = useState({})
  const [notesById, setNotesById] = useState({})
  const meta = getLevelMeta(level)
  const pct = progress.total > 0 ? Math.round((progress.completed / progress.total) * 100) : 0

  const getCode = (ch) => (drafts[ch.id] !== undefined ? drafts[ch.id] : ch.starter_code || '')

  const handleToggle = async (challenge, nextCompleted) => {
    setBusyId(challenge.id)
    try {
      await onToggleComplete(challenge.id, nextCompleted)
      if (nextCompleted) {
        setNotesById((prev) => ({ ...prev, [challenge.id]: 'Saved to your practice progress.' }))
        setBurstId(challenge.id)
        window.setTimeout(() => setBurstId(null), 1300)
      } else {
        setNotesById((prev) => ({ ...prev, [challenge.id]: '' }))
      }
    } finally {
      setBusyId(null)
    }
  }

  const handleCheckAndComplete = async (ch) => {
    const code = getCode(ch).trim()
    if (!code) {
      setNotesById((prev) => ({ ...prev, [ch.id]: 'Write your solution in the editor before marking complete.' }))
      return
    }
    if (ch.starter_code && code === ch.starter_code.trim() && /\bpass\b/.test(code)) {
      setNotesById((prev) => ({ ...prev, [ch.id]: 'Replace the `pass` placeholder with your implementation first.' }))
      return
    }
    await handleToggle(ch, true)
  }

  return (
    <section aria-labelledby="challenges-heading" className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 id="challenges-heading" className="text-lg font-semibold text-[var(--text)]">
              Practice Challenges
            </h2>
            <LevelBadge level={level} />
            <Badge tone="neutral">Self-reported &amp; interactive</Badge>
          </div>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Edit the starter code, verify against the checklist, and mark complete (tracked separately from quiz accuracy).
          </p>
        </div>

        <div className="w-full sm:w-56 space-y-1.5">
          <div className="flex items-center justify-between text-xs">
            <span className="text-[var(--text-muted)]">Practice progress</span>
            <span className="font-semibold tabular-nums text-[var(--text)]">
              {progress.completed}/{progress.total} ({pct}%)
            </span>
          </div>
          <div className="h-2 rounded-full bg-[var(--surface-2)] overflow-hidden">
            <motion.div
              className="h-full w-full rounded-full"
              style={{ transformOrigin: '0% 50%', backgroundColor: meta.colorVar }}
              initial={false}
              animate={{ scaleX: pct / 100 }}
              transition={prefersReduced ? { duration: 0 } : springSnappy}
            />
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {challenges.map((ch) => {
          const isBusy = busyId === ch.id
          const feedback = notesById[ch.id]
          return (
            <Card key={ch.id} spotlight={false} className="relative p-5 space-y-4 overflow-hidden">
              {burstId === ch.id ? <Confetti active /> : null}
              <div className="flex items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <Code2 className="h-4 w-4 text-[var(--accent-cyan)] shrink-0" aria-hidden="true" />
                    <h3 className="text-sm font-semibold text-[var(--text)]">{ch.title}</h3>
                  </div>
                  <p className="text-xs text-[var(--text-muted)] leading-relaxed">{ch.goal}</p>
                </div>
                <Badge tone="neutral" icon={Clock}>
                  Target {ch.target_minutes}
                </Badge>
              </div>

              <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/60 overflow-hidden">
                <div className="flex items-center justify-between px-3 py-1.5 border-b border-[var(--border)] text-[11px] font-medium text-[var(--text-muted)]">
                  <span>Workspace ({ch.language || 'python'})</span>
                  <button
                    type="button"
                    onClick={() => {
                      setDrafts((prev) => ({ ...prev, [ch.id]: ch.starter_code || '' }))
                      setNotesById((prev) => ({ ...prev, [ch.id]: '' }))
                    }}
                    className="inline-flex items-center gap-1 hover:text-[var(--text)] cursor-pointer"
                  >
                    <RotateCcw className="h-3 w-3" aria-hidden="true" />
                    Reset
                  </button>
                </div>
                <textarea
                  value={getCode(ch)}
                  onChange={(e) => {
                    setDrafts((prev) => ({ ...prev, [ch.id]: e.target.value }))
                    if (notesById[ch.id]) setNotesById((prev) => ({ ...prev, [ch.id]: '' }))
                  }}
                  rows={6}
                  spellCheck={false}
                  aria-label={`${ch.title} code editor`}
                  className="w-full bg-transparent p-3 font-mono text-xs text-[var(--text)] focus:outline-none resize-y"
                />
              </div>

              <div className="space-y-1.5">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Acceptance checklist
                </p>
                <ul className="space-y-1 text-xs text-[var(--text-muted)] list-disc pl-4">
                  {(ch.checklist || []).map((line) => (
                    <li key={line}>{line}</li>
                  ))}
                </ul>
              </div>

              {feedback ? (
                <p className={`text-xs ${ch.completed ? 'text-[var(--success)]' : 'text-[var(--warning)]'}`}>
                  {feedback}
                </p>
              ) : null}

              <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-[var(--border)]">
                <Button
                  type="button"
                  size="sm"
                  variant={ch.completed ? 'secondary' : 'primary'}
                  loading={isBusy}
                  onClick={() => (ch.completed ? handleToggle(ch, false) : handleCheckAndComplete(ch))}
                >
                  <Check className="h-3.5 w-3.5" aria-hidden="true" />
                  {ch.completed ? 'Completed (click to undo)' : 'Check & Mark Complete'}
                </Button>
                {ch.completed ? (
                  <Badge tone="success" icon={Check}>
                    Done
                  </Badge>
                ) : null}
              </div>
            </Card>
          )
        })}
      </div>
    </section>
  )
}
