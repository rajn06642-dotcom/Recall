import { clearStudyTools } from '../hooks/useStudyTools'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Download, Flag, CircleHelp, Trash2 } from 'lucide-react'
import { useAuth } from '../context/useAuth'
import { useToast } from '../context/useToast'
import { api } from '../services/api'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Modal } from '../components/ui/Modal'
import { PageTransition } from '../components/ui/PageTransition'

export default function HelpPage() {
  const { student, logout } = useAuth()
  const { pushToast } = useToast()
  const navigate = useNavigate()

  const [deleteOpen, setDeleteOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [comment, setComment] = useState('')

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
      clearStudyTools(student.id)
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
    setBusy(true)
    try {
      await api.submitFeedback({
        item_type: 'tutor',
        item_id: 'help-page',
        rating: 'flag',
        flag_reason: 'User transparency report',
        comment: comment.trim(),
      })
      setComment('')
      pushToast({ title: 'Feedback submitted', description: 'Thank you for flagging.', variant: 'success' })
    } catch (err) {
      pushToast({ title: 'Could not send feedback', description: err.message, variant: 'error' })
    } finally {
      setBusy(false)
    }
  }


  return (
    <PageTransition className="max-w-4xl mx-auto space-y-6">
      <header className="space-y-2">
        <Badge tone="cyan" icon={CircleHelp}>Help</Badge>
        <h1 className="text-3xl font-bold text-[var(--text)]">How can we help?</h1>
        <p className="text-sm text-[var(--text-muted)]">Pick a question to see what to do next.</p>
      </header>
      <Card className="px-5 divide-y divide-[var(--border)]">
        {[
          ['Where do I start?', 'Pick a topic and try a Beginner quiz. Check your answers afterwards to see what to practise.', '/topics', 'Choose a topic'],
          ['What does retention mean?', 'It means how well you remember what you studied. Longer bars mean you may remember more. Your first quiz or study session starts your estimate.', '/retention', 'Check my memory'],
          ['What should I practise first?', 'Learning Predictor puts the lesson you may forget first at the top. Choose a lesson to see your memory forecast.', '/learning-predictor', 'Open Learning Predictor'],
          ['How do I track study time?', 'Choose a topic and start the timer. Pause when you step away. Save whole minutes to Workspace when you finish. Breaks do not count.', '/focus', 'Open Focus Timer'],
          ['Where do reminders appear?', 'Reminders and your current timer are saved on this browser. Look for alerts inside Recall outside quizzes. If you close Recall, due reminders appear when you return.', '/reminders', 'Open Reminders'],
          ['When should I review?', 'Open your schedule and start with the first task. For extra examples, open Practice ideas from Flora in the same planner.', '/planner', 'Open Revision Planner'],
          ['How do I upload my syllabus?', 'In Workspace, choose Upload document. Use a PDF with selectable text, DOCX, TXT or Markdown. Check the preview and remove personal details before sending the text for analysis.', '/workspace', 'Open Workspace'],
          ['Can Flora explain a mistake?', 'Open your quiz result and ask Flora about your mistakes. You can also ask for a simpler example. AI can make mistakes, so check important answers with your teacher or notes.', '/history', 'Find my quiz'],
        ].map(([question, answer, to, action]) => (
          <details key={to} className="py-4">
            <summary className="cursor-pointer font-semibold text-[var(--text)]">{question}</summary>
            <p className="my-3 text-sm leading-relaxed text-[var(--text-muted)]">{answer}</p>
            <Link className="text-sm font-semibold text-[var(--accent-cyan)] underline" to={to}>{action}</Link>
          </details>
        ))}
      </Card>
      <details className="rounded-2xl border border-[var(--border)] p-4">
        <summary className="cursor-pointer font-semibold text-[var(--text)]">How do I export or delete my records?</summary>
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
      </details>

      <Card className="p-5 space-y-3">
        <h2 className="text-base font-semibold text-[var(--text)]">Report a problem</h2>
        <form onSubmit={handleFeedback} className="flex flex-col sm:flex-row gap-2.5">
          <input
            type="text"
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            aria-label="Describe a problem" placeholder="What went wrong?"
            className="flex-1 h-10 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] px-3.5 text-sm text-[var(--text)]"
          />
          <Button type="submit" variant="secondary" size="md" disabled={busy || !comment.trim()}>
            <Flag className="h-4 w-4 text-[var(--warning)]" aria-hidden="true" />
            Send feedback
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
