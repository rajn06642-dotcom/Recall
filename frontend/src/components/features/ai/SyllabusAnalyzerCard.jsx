import { useState } from 'react'
import { Sparkles, Upload, X } from 'lucide-react'
import { readSyllabus, MAX_TEXT } from '../../../services/readSyllabus'
import { api } from '../../../services/api'
import { AiGeneratedBadge, Badge } from '../../ui/Badge'
import { Button } from '../../ui/Button'
import { Card } from '../../ui/Card'

export function SyllabusAnalyzerCard() {
  const [text, setText] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)

  const [reading, setReading] = useState(false)
  const [document, setDocument] = useState(null)
  const busy = loading || reading

  async function upload(event) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    setError(null)
    setReading(true)
    setResult(null)
    try {
      const parsed = await readSyllabus(file)
      setDocument({ name: file.name, warning: parsed.warning })
      setText(parsed.text)
    } catch (err) {
      setError(err.message)
    } finally {
      setReading(false)
    }
  }

  const handleAnalyze = async (e) => {
    e.preventDefault()
    if (busy || text.trim().length > MAX_TEXT) return
    if (text.trim().length < 10) {
      setError('Provide at least 10 characters of syllabus or study notes.')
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
            {result?.source === 'gemini' && <AiGeneratedBadge />}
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
            Upload a syllabus or paste your notes. Review the text before sending it for analysis.
          </p>
        </div>
      </div>

      <form onSubmit={handleAnalyze} className="space-y-3">
        <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-dashed border-[var(--accent-violet)] bg-[var(--accent-violet-soft)] p-4">
          <label className="relative flex items-center gap-2 rounded-xl bg-[var(--surface-solid)] px-4 py-2 text-sm font-semibold text-[var(--text)] focus-within:ring-2">
            <Upload size={17} aria-hidden="true" />
            {reading ? 'Reading document...' : document ? 'Replace document' : 'Upload document'}
            <input type="file" accept=".pdf,.docx,.txt,.md" disabled={busy} onChange={upload}
              className="absolute inset-0 w-full cursor-pointer opacity-0" />
          </label>
          <span role="status" className="min-w-0 flex-1 break-words text-xs text-[var(--text-muted)]">
            {document?.name || 'PDF, DOCX, TXT or Markdown up to 10 MB'}
          </span>
          {document && <button type="button" disabled={busy} aria-label="Remove document"
            onClick={() => { setDocument(null); setText(''); setError(null); setResult(null) }}>
            <X size={18} />
          </button>}
        </div>
        {document?.warning && <p role="alert" className="text-xs text-[var(--warning)]">{document.warning}</p>}
        <label htmlFor="syllabus-notes-input" className="sr-only">Paste syllabus or study notes</label>
        <textarea
          id="syllabus-notes-input"
          rows={document ? 8 : 3}
          disabled={busy}
          value={text}
          onChange={(e) => { setText(e.target.value); setResult(null); setError(null) }}
          placeholder="e.g. Python dictionaries, list comprehensions, exception handling, Pandas groupby and merge..."
          className="w-full rounded-xl border border-[var(--border)] bg-[var(--surface-solid)] p-3 text-sm text-[var(--text)]"
        />
        <p className="text-xs text-[var(--text-muted)]">
          {text.trim().length.toLocaleString()} / 60,000 characters. Only the text above is sent to the AI service when you extract topics.
        </p>
        {text.trim().length > MAX_TEXT && <p role="alert" className="text-xs text-[var(--danger)]">Split this document into smaller sections before extracting.</p>}
        {error ? <p role="alert" className="text-xs text-[var(--danger)]">{error}</p> : null}
        <Button type="submit" variant="ai" size="sm" loading={loading} disabled={busy || text.trim().length > MAX_TEXT}>
          <Sparkles className="h-4 w-4" aria-hidden="true" />
          Extract subtopics
        </Button>
      </form>

      {result?.source === 'fallback' && <p role="status" className="text-sm text-[var(--text-muted)]">
        Showing an outline from your text. AI estimates are unavailable. Check the headings before using them.
      </p>}
      {result?.subtopics?.length ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 pt-2 border-t border-[var(--border)]">
          {result.subtopics.map((sub, i) => (
            <div key={`${sub.name}-${i}`} className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/70 p-3 space-y-1.5 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold break-all text-[var(--text)]">{sub.name}</span>
                {sub.difficulty != null && <Badge tone={sub.difficulty >= 4 ? 'danger' : sub.difficulty >= 3 ? 'warning' : 'success'}>
                  Diff {sub.difficulty}/5
                </Badge>}
              </div>
              {sub.prerequisites?.length > 0 && <p className="text-[var(--text-muted)]">
                Prerequisites  {sub.prerequisites.join(', ')}
              </p>}
            </div>
          ))}
        </div>
      ) : null}
    </Card>
  )
}
