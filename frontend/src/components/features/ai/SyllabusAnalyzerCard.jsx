import { useState } from 'react'
import { Sparkles } from 'lucide-react'
import { api } from '../../../services/api'
import { AiGeneratedBadge, Badge } from '../../ui/Badge'
import { Button } from '../../ui/Button'
import { Card } from '../../ui/Card'

export function SyllabusAnalyzerCard() {
  const [text, setText] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)

  const handleAnalyze = async (e) => {
    e.preventDefault()
    if (text.trim().length < 10) {
      setError('Paste at least 10 characters of syllabus or study notes.')
      return
    }
    setError(null)
    setLoading(true)
    try {
      const data = await api.analyzeSyllabus({ text: text.trim() })
      setResult(data)
    } catch (err) {
      setError(err?.message || 'Could not analyze syllabus text.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <Card tone="ai" spotlight={false} className="p-5 sm:p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="space-y-0.5">
          <div className="flex flex-wrap items-center gap-2">
            <AiGeneratedBadge />
            {result?.generated_by ? (
              <Badge tone="neutral">
                {typeof result.generated_by === 'object'
                  ? `${result.generated_by.provider} · ${result.generated_by.model}`
                  : result.generated_by}
              </Badge>
            ) : null}
          </div>
          <h2 className="text-base font-semibold text-[var(--text)]">Syllabus &amp; notes topic analyzer</h2>
          <p className="text-xs text-[var(--text-muted)]">
            Splits pasted syllabus text into atomic subtopics, estimated difficulty (1–5), and prerequisites.
          </p>
        </div>
      </div>

      <form onSubmit={handleAnalyze} className="space-y-3">
        <label htmlFor="syllabus-notes-input" className="sr-only">Paste syllabus or study notes</label>
        <textarea
          id="syllabus-notes-input"
          rows={3}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="e.g. Python dictionaries, list comprehensions, exception handling, Pandas groupby and merge..."
          className="w-full rounded-xl border border-[var(--border)] bg-[var(--surface-solid)] p-3 text-sm text-[var(--text)]"
        />
        {error ? <p role="alert" className="text-xs text-[var(--danger)]">{error}</p> : null}
        <Button type="submit" variant="ai" size="sm" loading={loading}>
          <Sparkles className="h-4 w-4" aria-hidden="true" />
          Extract subtopics
        </Button>
      </form>

      {result?.subtopics?.length ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 pt-2 border-t border-[var(--border)]">
          {result.subtopics.map((sub, i) => (
            <div key={`${sub.name}-${i}`} className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/70 p-3 space-y-1.5 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-[var(--text)]">{sub.name}</span>
                <Badge tone={sub.difficulty >= 4 ? 'danger' : sub.difficulty >= 3 ? 'warning' : 'success'}>
                  Diff {sub.difficulty}/5
                </Badge>
              </div>
              <p className="text-[var(--text-muted)]">
                Prereqs: {sub.prerequisites?.length ? sub.prerequisites.join(', ') : 'None'}
              </p>
            </div>
          ))}
        </div>
      ) : null}
    </Card>
  )
}
