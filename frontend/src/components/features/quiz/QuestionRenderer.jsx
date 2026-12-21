import { motion, useReducedMotion } from 'framer-motion'
import { Check } from 'lucide-react'
import { MULTI_SELECT_SCORING } from '../../../config/levels'
import { easeOutCalm } from '../../../motion/variants'
import { Badge } from '../../ui/Badge'
import { CodeBlock } from '../../ui/CodeBlock'
import { QuizOptionButton } from './QuizOptionButton'
import { ScenarioBanner } from './ScenarioBanner'

const TYPE_LABEL = {
  mcq: 'Single choice',
  scenario: 'Scenario',
  code_output: 'Predict the output',
  bug_fix: 'Fix the bug',
  multi_select: 'Multi-select',
  case_study: 'Case study',
}

export function QuestionRenderer({ question, value, onChange }) {
  const prefersReduced = useReducedMotion()

  const toggleMulti = (option) => {
    const current = Array.isArray(value) ? value : []
    const next = current.includes(option)
      ? current.filter((item) => item !== option)
      : [...current, option]
    onChange(next)
  }

  const updateSub = (subId, option) => {
    const current = value && typeof value === 'object' ? value : {}
    onChange({ ...current, [subId]: option })
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="neutral">{TYPE_LABEL[question.type] || 'Question'}</Badge>
        {question.type === 'multi_select' ? (
          <Badge tone="warning">Scoring: {MULTI_SELECT_SCORING}</Badge>
        ) : null}
      </div>

      {question.scenario ? (
        <ScenarioBanner industry={question.scenario.industry} text={question.scenario.text} />
      ) : null}

      <h1 className="text-lg sm:text-xl font-semibold text-[var(--text)] leading-snug">
        {question.prompt}
      </h1>

      {question.code ? (
        <motion.div
          initial={prefersReduced ? { opacity: 1 } : { opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: prefersReduced ? 0 : 0.28, delay: 0.06, ease: easeOutCalm }}
        >
          <CodeBlock code={question.code.source} language={question.code.language || 'python'} />
        </motion.div>
      ) : null}

      {question.type === 'multi_select' ? (
        <fieldset className="space-y-2.5">
          <legend className="text-xs font-medium text-[var(--text-muted)] mb-2">
            Select all that apply ({MULTI_SELECT_SCORING} scoring rule).
          </legend>
          {(question.options || []).map((option) => {
            const checked = Array.isArray(value) && value.includes(option)
            return (
              <label
                key={option}
                className={`flex items-start gap-3.5 rounded-2xl border p-4 cursor-pointer transition-colors ${
                  checked
                    ? 'border-[var(--accent-cyan)] bg-[var(--accent-cyan-soft)]'
                    : 'border-[var(--border)] bg-[var(--surface-2)]/70 hover:border-[var(--border-strong)]'
                }`}
              >
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => toggleMulti(option)}
                  className="sr-only"
                />
                <span
                  aria-hidden="true"
                  className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-md border ${
                    checked
                      ? 'bg-[var(--accent-cyan)] border-[var(--accent-cyan)] text-slate-950'
                      : 'bg-[var(--surface-solid)] border-[var(--border-strong)]'
                  }`}
                >
                  {checked ? <Check className="h-3.5 w-3.5" strokeWidth={3} /> : null}
                </span>
                <span className="text-sm sm:text-[15px] text-[var(--text)] leading-snug">
                  {option}
                </span>
              </label>
            )
          })}
        </fieldset>
      ) : question.type === 'case_study' ? (
        <div className="space-y-5">
          {(question.sub_questions || []).map((sub, sIdx) => {
            const subValue = value && typeof value === 'object' ? value[sub.id] : ''
            return (
              <div
                key={sub.id}
                className="rounded-2xl border border-[var(--border)] bg-[var(--surface-2)]/40 p-4 space-y-3"
              >
                <p className="text-sm font-semibold text-[var(--text)]">
                  Part {sIdx + 1}: {sub.prompt}
                </p>
                <div className="space-y-2.5" role="radiogroup" aria-label={sub.prompt}>
                  {sub.options.map((opt, idx) => (
                    <QuizOptionButton
                      key={opt}
                      index={idx}
                      label={opt}
                      selected={subValue === opt}
                      onClick={() => updateSub(sub.id, opt)}
                    />
                  ))}
                </div>
              </div>
            )
          })}
        </div>
      ) : (
        <div className="space-y-3" role="radiogroup" aria-label="Answer options">
          {(question.options || []).map((option, idx) => (
            <QuizOptionButton
              key={option}
              index={idx}
              label={option}
              selected={value === option}
              onClick={() => onChange(option)}
            />
          ))}
        </div>
      )}
    </div>
  )
}
