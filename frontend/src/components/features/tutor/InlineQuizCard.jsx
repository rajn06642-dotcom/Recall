import { useState } from 'react'
import { AiGeneratedBadge } from '../../ui/Badge'
import { Card } from '../../ui/Card'
import { QuizOptionButton } from '../quiz/QuizOptionButton'

export function InlineQuizCard({ question }) {
  const [selected, setSelected] = useState(null)
  const answered = selected !== null
  const hasKey = Boolean(question.correct_answer)
  const isCorrect = hasKey && selected === question.correct_answer

  return (
    <Card tone="ai" spotlight={false} className="p-4 sm:p-5 space-y-3.5">
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-semibold uppercase tracking-wider text-[var(--accent-violet)]">
          Quick practice check
        </p>
        <AiGeneratedBadge />
      </div>
      <p className="text-sm font-medium text-[var(--text)] leading-snug">{question.question}</p>
      <div className="space-y-2">
        {question.options.map((option, idx) => {
          let state = 'default'
          if (answered && hasKey) {
            if (option === question.correct_answer) state = 'correct'
            else if (option === selected) state = 'incorrect'
          }
          return (
            <QuizOptionButton
              key={option}
              index={idx}
              label={option}
              selected={selected === option}
              state={state}
              disabled={answered}
              onClick={() => setSelected(option)}
            />
          )
        })}
      </div>
      {answered ? (
        <div
          className={`rounded-xl p-3 text-xs leading-relaxed border ${
            hasKey
              ? isCorrect
                ? 'bg-[var(--success-soft)] border-[var(--success)]/30 text-[var(--text)]'
                : 'bg-[var(--danger-soft)] border-[var(--danger)]/30 text-[var(--text)]'
              : 'bg-[var(--surface-2)] border-[var(--border)] text-[var(--text-muted)]'
          }`}
        >
          {hasKey ? (
            <p className="font-semibold mb-0.5">
              {isCorrect ? 'Correct!' : `Not quite — correct answer: ${question.correct_answer}`}
            </p>
          ) : null}
          {question.explanation ? <p>{question.explanation}</p> : <p>Answer recorded.</p>}
        </div>
      ) : null}
    </Card>
  )
}
