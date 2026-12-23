import { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { RefreshCw, Send, Sparkles } from 'lucide-react'
import { LEVEL_ORDER, LEVELS } from '../config/levels'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import { Companion } from '../components/Companion'
import { InlineQuizCard } from '../components/features/tutor/InlineQuizCard'
import { AiGeneratedBadge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { ChatBubble } from '../components/ui/ChatBubble'
import { PageTransition } from '../components/ui/PageTransition'
import { TypingIndicator } from '../components/ui/TypingIndicator'

const PROMPT_CHIPS = [
  { label: 'Explain at Beginner level', type: 'explain', levelOverride: 'beginner' },
  { label: 'Give me an Intermediate bug', type: 'explain', levelOverride: 'intermediate' },
  { label: 'Give me a Hard scenario', type: 'explain', levelOverride: 'hard' },
  { label: 'Quiz me', type: 'quiz' },
]

export default function TutorPage() {
  const [searchParams] = useSearchParams()
  const initialTopic = searchParams.get('topic') || 'python-fundamentals'
  const rawLevel = searchParams.get('level') || 'beginner'
  const initialLevel = LEVELS[rawLevel] ? rawLevel : 'beginner'
  const contextParam = searchParams.get('context')
  const attemptIdParam = searchParams.get('attemptId')

  const topicsState = useAsync(() => api.getTopics(), [])
  const topics = topicsState.data?.topics || []

  const [topicId, setTopicId] = useState(initialTopic)
  const [level, setLevel] = useState(initialLevel)
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [lastError, setLastError] = useState(null)
  const [pendingRetry, setPendingRetry] = useState(null)
  const [messages, setMessages] = useState([
    {
      id: 'welcome',
      role: 'assistant',
      content:
        'Hi! I am **Mira**, your AI study assistant. What are you working on? I can explain a concept, walk through an example, or quiz you.',
      stream: false,
    },
  ])

  const endRef = useRef(null)
  const autoPromptRanRef = useRef(false)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages, busy])

  const sendMessage = async (promptText, kind = 'explain', levelOverride = null, retry = false) => {
    const trimmed = promptText.trim()
    if (!trimmed || busy) return
    const targetLevel = levelOverride || level
    if (levelOverride) setLevel(levelOverride)

    setLastError(null)
    setPendingRetry(null)

    if (!retry) setMessages((prev) => [
      ...prev,
      { id: `u-${Date.now()}`, role: 'user', content: trimmed, stream: false },
    ])
    if (!retry) setInput('')
    setBusy(true)

    try {
      if (kind === 'quiz' || /^quiz me[.!?]*$/i.test(trimmed)) {
        const res = await api.generateQuiz({ topic_id: topicId, level: targetLevel, count: 1 })
        if (!res.questions?.length) throw new Error('No questions available. Try another topic.')
        setMessages((prev) => [
          ...prev,
          {
            id: `a-${Date.now()}`,
            role: 'assistant',
            content: `Here is a quick ${LEVELS[targetLevel].label}-level practice check:`,
            questions: res.questions,
            source: res.source,
            stream: true,
          },
        ])
      } else {
        const history = messages.filter(m => m.id !== 'welcome').slice(retry ? -11 : -10, retry ? -1 : undefined)
          .map(m => ({ role: m.role, content: [m.content, ...(m.questions || []).map(q => q.question || q.prompt)].join('\n') }))
        const res = await api.chatTutor({
          topic_id: topicId,
          level: targetLevel,
          message: trimmed,
          history,
          attempt_id: topicId === initialTopic && targetLevel === initialLevel ? attemptIdParam || undefined : undefined,
        })
        setMessages((prev) => [
          ...prev,
          {
            id: `a-${Date.now()}`,
            role: 'assistant',
            content: res.reply || res.answer,
            source: res.source,
            stream: true,
          },
        ])
      }
    } catch (err) {
      setLastError(err?.message || 'Could not reach the AI Tutor.')
      setPendingRetry({ text: trimmed, kind, levelOverride: targetLevel })
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => {
    if (contextParam === 'mistakes' && !autoPromptRanRef.current) {
      autoPromptRanRef.current = true
      sendMessage(
        `Explain my mistakes from my ${LEVELS[initialLevel].label} quiz.`,
        'explain',
        initialLevel
      )
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [contextParam])

  return (
    <PageTransition className="flex flex-col gap-5 max-w-4xl mx-auto">
      <header className="study-banner tutor-banner space-y-1">
        <Companion compact gesture={busy ? 'thinking' : lastError ? 'idle' : messages.length > 1 ? 'answer' : 'wave'} />
        <div className="flex flex-wrap items-center gap-2">
          <AiGeneratedBadge />
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[var(--text)]">
          Mira &middot; AI Tutor
        </h1>
        <p className="text-sm text-[var(--text-muted)]">
          Ask a question or try a short practice quiz.
        </p>
        <div className="flex flex-wrap gap-2 pt-2 text-sm">
          <select className="rounded-lg p-2 bg-[var(--surface)] border border-[var(--border)]" aria-label="Topic" value={topicId} onChange={e => { setTopicId(e.target.value); setMessages(prev => prev.slice(0, 1)); setPendingRetry(null); setLastError(null) }} disabled={busy}>
            {topics.map(t => <option key={t.topic_id} value={t.topic_id}>{t.name}</option>)}
          </select>
          <select className="rounded-lg p-2 bg-[var(--surface)] border border-[var(--border)]" aria-label="Difficulty" value={level} onChange={e => setLevel(e.target.value)} disabled={busy}>
            {LEVEL_ORDER.map(id => <option key={id} value={id}>{LEVELS[id].label}</option>)}
          </select>
        </div>
      </header>

      <Card tone="ai" spotlight={false} className="flex flex-col min-h-[460px] max-h-[65vh] overflow-hidden">
        <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5">
          {messages.map((msg) => (
            <ChatBubble key={msg.id} role={msg.role} content={msg.content} stream={msg.stream} source={msg.source}>
              {msg.questions?.length ? (
                <div className="space-y-3 pt-1">
                  {msg.questions.map((q) => (
                    <InlineQuizCard key={q.id} question={q} />
                  ))}
                </div>
              ) : null}
            </ChatBubble>
          ))}

          {busy ? (
            <div className="flex items-start gap-3">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[var(--accent-violet-soft)] text-[var(--accent-violet)] border border-[var(--accent-violet)]/30">
                <Sparkles className="h-4 w-4" aria-hidden="true" />
              </div>
              <TypingIndicator />
            </div>
          ) : null}

          {lastError ? (
            <div
              role="alert"
              className="rounded-2xl border border-[var(--danger)]/30 bg-[var(--danger-soft)] p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs sm:text-sm"
            >
              <span className="text-[var(--text)]">{lastError}</span>
              {pendingRetry ? (
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() =>
                    sendMessage(pendingRetry.text, pendingRetry.kind, pendingRetry.levelOverride, true)
                  }
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Retry
                </Button>
              ) : null}
            </div>
          ) : null}
          <div ref={endRef} />
        </div>

        <div className="border-t border-[var(--border)] bg-[var(--surface-solid)]/60 p-3.5 sm:p-4 space-y-3">
          <div className="flex flex-wrap gap-2">
            {PROMPT_CHIPS.map((chip) => (
              <button
                key={chip.label}
                type="button"
                disabled={busy}
                onClick={() => sendMessage(chip.label, chip.type, chip.levelOverride)}
                className="rounded-full border border-[var(--accent-violet)]/30 bg-[var(--accent-violet-soft)] px-3 py-1.5 text-xs font-medium text-[var(--text)] hover:border-[var(--accent-violet)] transition-colors cursor-pointer disabled:opacity-50"
              >
                {chip.label}
              </button>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault()
              sendMessage(input, 'explain')
            }}
            className="flex items-center gap-2.5"
          >
            <label htmlFor="tutor-input" className="sr-only">
              Ask the AI Tutor a question
            </label>
            <input
              id="tutor-input"
              maxLength={8000}
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={`Ask about ${LEVELS[level].label}-level concepts...`}
              disabled={busy}
              className="flex-1 h-11 rounded-xl border border-[var(--border)] bg-[var(--surface-2)] px-4 text-sm text-[var(--text)] placeholder:text-[var(--text-muted)]/75 focus:border-[var(--accent-violet)] focus:outline-none disabled:opacity-60"
            />
            <Button type="submit" variant="ai" disabled={busy || !input.trim()} className="h-11 px-4">
              <Send className="h-4 w-4" aria-hidden="true" />
              <span className="hidden sm:inline">Send</span>
            </Button>
          </form>
        </div>
      </Card>
    </PageTransition>
  )
}
