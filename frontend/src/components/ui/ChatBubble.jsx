import { useEffect, useState } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import { Sparkles, User } from 'lucide-react'
import { fadeUp } from '../../motion/variants'
import { AiGeneratedBadge } from './Badge'

function renderInlineFormatted(text) {
  const parts = String(text || '').split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g)
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <strong key={idx} className="font-semibold text-[var(--text)]">
          {part.slice(2, -2)}
        </strong>
      )
    }
    if (part.startsWith('`') && part.endsWith('`')) {
      return (
        <code
          key={idx}
          className="rounded bg-[var(--surface-solid)]/80 px-1.5 py-0.5 text-[0.85em] border border-[var(--border)]"
        >
          {part.slice(1, -1)}
        </code>
      )
    }
    if (part.startsWith('*') && part.endsWith('*')) {
      return (
        <em key={idx} className="italic">
          {part.slice(1, -1)}
        </em>
      )
    }
    return part
  })
}

export function ChatBubble({
  role = 'assistant',
  content = '',
  stream = false,
  source,
  onStreamComplete,
  children,
}) {
  const prefersReduced = useReducedMotion()
  const shouldStream = stream && role === 'assistant' && !prefersReduced
  const [frame, setFrame] = useState(null)
  const visibleLength = !shouldStream ? content.length : frame?.text === content ? frame.length : 0

  useEffect(() => {
    if (!shouldStream) return
    const step = Math.max(2, Math.ceil(content.length / 75))
    let length = 0
    const timer = window.setInterval(() => {
      length = Math.min(content.length, length + step)
      setFrame({ text: content, length })
      if (length === content.length) {
        window.clearInterval(timer)
        onStreamComplete?.()
      }
    }, 18)
    return () => window.clearInterval(timer)
  }, [content, shouldStream, onStreamComplete])

  const isUser = role === 'user'
  const shownText = content.slice(0, visibleLength)
  const isStreaming = visibleLength < content.length

  return (
    <motion.div
      variants={fadeUp}
      initial="hidden"
      animate="visible"
      className={`flex gap-3 ${isUser ? 'justify-end' : 'justify-start'}`}
    >
      {!isUser ? (
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[var(--accent-violet-soft)] text-[var(--accent-violet)] border border-[var(--accent-violet)]/30 mt-0.5">
          <Sparkles className="h-4 w-4" aria-hidden="true" />
        </div>
      ) : null}

      <div className={`max-w-[85%] sm:max-w-[78%] space-y-2 ${isUser ? 'items-end flex flex-col' : ''}`}>
        {!isUser && source === 'gemini' && <AiGeneratedBadge />}
        {['bank', 'review', 'demo'].includes(source) && (
          <span className="text-xs text-[var(--text-muted)]">
            {{ bank: 'Question bank', review: 'Quiz review', demo: 'Demo response' }[source]}
          </span>
        )}
        {content ? (
          <div
            className={`rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap [overflow-wrap:anywhere] ${
              isUser
                ? 'rounded-tr-sm bg-[var(--accent-cyan-soft)] border border-[var(--accent-cyan)]/30 text-[var(--text)]'
                : 'rounded-tl-sm bg-[var(--surface-2)] border border-[var(--accent-violet)]/25 text-[var(--text)]'
            }`}
          >
            {shownText.split('\n').map((line, i, arr) => (
              <span key={i}>
                {renderInlineFormatted(line)}
                {i < arr.length - 1 ? '\n' : null}
              </span>
            ))}
            {isStreaming ? (
              <span
                className="inline-block ml-0.5 h-3.5 w-1.5 bg-[var(--accent-violet)] align-middle animate-pulse"
                aria-hidden="true"
              />
            ) : null}
          </div>
        ) : null}
        {children}
      </div>

      {isUser ? (
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[var(--surface-2)] text-[var(--text-muted)] border border-[var(--border)] mt-0.5">
          <User className="h-4 w-4" aria-hidden="true" />
        </div>
      ) : null}
    </motion.div>
  )
}
