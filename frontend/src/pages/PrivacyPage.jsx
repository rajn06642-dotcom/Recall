import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Clock, Download, Flag, Shield, Trash2 } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { api } from '../services/api'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Modal } from '../components/ui/Modal'
import { PageTransition } from '../components/ui/PageTransition'

export default function PrivacyPage() {
  const { student, logout } = useAuth()
  const { pushToast } = useToast()
  const navigate = useNavigate()

  const [deleteOpen, setDeleteOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [comment, setComment] = useState('')
  const [clockOffset, setClockOffset] = useState(0)

  const handleExport = async () => {
    setBusy(true)
    try {
      const payload = await api.exportData()
      const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `recall-export-${student?.id || 'student'}.json`
      a.click()
      URL.revokeObjectURL(url)
      pushToast({ title: 'Data export downloaded', description: 'Saved as JSON.', variant: 'success' })
    } catch (err) {
      pushToast({ title: 'Export failed', description: err?.message || 'Try again.', variant: 'error' })
    } finally {
      setBusy(false)
    }
  }

  const handleDelete = async () => {
    setBusy(true)
    try {
      await api.deleteData()
      setDeleteOpen(false)
      logout()
      pushToast({ title: 'Account data deleted', description: 'All records removed.', variant: 'info' })
      navigate('/login', { replace: true })
    } catch (err) {
      pushToast({ title: 'Delete failed', description: err?.message || 'Try again.', variant: 'error' })
    } finally {
      setBusy(false)
    }
  }

  const handleFeedback = async (e) => {
    e.preventDefault()
    if (!comment.trim()) return
    await api.submitFeedback({
      item_type: 'tutor',
      item_id: 'privacy-page',
      rating: 'flag',
      flag_reason: 'User transparency report',
      comment: comment.trim(),
    })
    setComment('')
    pushToast({ title: 'Feedback submitted', description: 'Thank you for flagging.', variant: 'success' })
  }

  const handleAdvance = async (days) => {
    try {
      const res = await api.advanceDemoDays(days)
      setClockOffset(res.offset_days ?? clockOffset + days)
      pushToast({
        title: `Demo clock advanced +${days} days`,
        description: `Simulated offset: ${res.offset_days} day(s). Visit Retention to inspect decay.`,
        variant: 'info',
      })
    } catch (err) {
      pushToast({ title: 'Demo clock unavailable', description: err?.message || 'DEMO_MODE disabled.', variant: 'warning' })
    }
  }

  return (
    <PageTransition className="max-w-4xl mx-auto space-y-6">
      <header className="space-y-1">
        <Badge tone="cyan" icon={Shield}>Responsible AI &amp; Transparency</Badge>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[var(--text)]">
          Privacy &amp; Controls
        </h1>
        <p className="text-sm text-[var(--text-muted)]">
          How Recall handles data, labels AI outputs, and lets you export or delete your records.
        </p>
      </header>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Card className="p-5 space-y-2.5">
          <h2 className="text-base font-semibold text-[var(--text)]">Data minimisation &amp; AI safety</h2>
          <ul className="list-disc pl-4 text-xs sm:text-sm text-[var(--text-muted)] space-y-1.5">
            <li>Only learning events (attempts, durations, hints) are stored; no PII is sent in LLM prompts.</li>
            <li>All LLM content is clearly labelled <strong>AI generated</strong>.</li>
            <li>Risk scores are produced by the ML/heuristic engine — never by the LLM.</li>
            <li>Quiz answer keys stay server-side until submission.</li>
          </ul>
        </Card>

        <Card className="p-5 space-y-4">
          <h2 className="text-base font-semibold text-[var(--text)]">Your data controls</h2>
          <p className="text-xs text-[var(--text-muted)]">
            Signed in as <strong className="text-[var(--text)]">{student?.name}</strong>. Export a JSON copy of your records or delete everything permanently.
          </p>
          <div className="flex flex-wrap gap-2.5">
            <Button variant="secondary" size="sm" loading={busy} onClick={handleExport}>
              <Download className="h-4 w-4" aria-hidden="true" />
              Export my data
            </Button>
            <Button variant="danger" size="sm" onClick={() => setDeleteOpen(true)}>
              <Trash2 className="h-4 w-4" aria-hidden="true" />
              Delete my data
            </Button>
          </div>
        </Card>
      </div>

      <Card className="p-5 space-y-3">
        <h2 className="text-base font-semibold text-[var(--text)]">Flag an AI output or concern</h2>
        <form onSubmit={handleFeedback} className="flex flex-col sm:flex-row gap-2.5">
          <input
            type="text"
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            placeholder="Describe any inaccurate explanation, quiz item, or privacy concern..."
            className="flex-1 h-10 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] px-3.5 text-sm text-[var(--text)]"
          />
          <Button type="submit" variant="secondary" size="md" disabled={!comment.trim()}>
            <Flag className="h-4 w-4 text-[var(--warning)]" aria-hidden="true" />
            Submit flag
          </Button>
        </form>
      </Card>

      <Modal
        open={deleteOpen}
        onClose={() => setDeleteOpen(false)}
        title="Delete all your learning data?"
        description="This permanently removes your attempts, study sessions, predictions, schedules, and account records."
        footer={
          <>
            <Button variant="ghost" onClick={() => setDeleteOpen(false)}>Cancel</Button>
            <Button variant="danger" loading={busy} onClick={handleDelete}>Confirm delete</Button>
          </>
        }
      />
    </PageTransition>
  )
}
