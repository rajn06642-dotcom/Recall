import { useState } from 'react'
import { Highlight, themes } from 'prism-react-renderer'
import { Check, Copy } from 'lucide-react'
import { useTheme } from '../../context/ThemeContext'

export function CodeBlock({
  code = '',
  language = 'python',
  showLineNumbers = true,
  title = null,
  className = '',
}) {
  const { theme } = useTheme()
  const [copied, setCopied] = useState(false)
  const prismTheme = theme === 'light' ? themes.github : themes.nightOwl

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(code)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1600)
    } catch {
      // Clipboard API unavailable in restricted contexts
    }
  }

  return (
    <div
      className={`rounded-2xl border border-[var(--border-strong)] overflow-hidden bg-[var(--surface-solid)] ${className}`}
    >
      <div className="flex items-center justify-between gap-2 px-3.5 py-2 border-b border-[var(--border)] bg-[var(--surface-2)]/80">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
          {title || language}
        </span>
        <button
          type="button"
          onClick={handleCopy}
          aria-label="Copy code snippet"
          className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-medium text-[var(--text-muted)] hover:text-[var(--text)] hover:bg-[var(--surface-solid)] cursor-pointer transition-colors"
        >
          {copied ? (
            <>
              <Check className="h-3.5 w-3.5 text-[var(--success)]" aria-hidden="true" />
              Copied
            </>
          ) : (
            <>
              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
              Copy
            </>
          )}
        </button>
      </div>

      <Highlight theme={prismTheme} code={String(code || '').trim()} language={language}>
        {({ className: preClass, style, tokens, getLineProps, getTokenProps }) => (
          <pre
            tabIndex={0}
            aria-label={`${language} code snippet`}
            className={`${preClass} overflow-x-auto p-4 text-xs sm:text-[13px] leading-relaxed font-mono m-0 focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-cyan)]`}
            style={{
              ...style,
              backgroundColor: 'transparent',
            }}
          >
            {tokens.map((line, i) => (
              <div key={i} {...getLineProps({ line })} className="table-row">
                {showLineNumbers ? (
                  <span
                    className="table-cell pr-4 select-none text-right text-[var(--text-muted)]/60 tabular-nums"
                    aria-hidden="true"
                  >
                    {i + 1}
                  </span>
                ) : null}
                <span className="table-cell">
                  {line.map((token, key) => (
                    <span key={key} {...getTokenProps({ token })} />
                  ))}
                </span>
              </div>
            ))}
          </pre>
        )}
      </Highlight>
    </div>
  )
}
