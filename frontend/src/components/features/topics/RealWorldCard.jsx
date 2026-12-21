import { useState } from 'react'
import { Briefcase, ChevronDown, ChevronUp } from 'lucide-react'
import { Badge } from '../../ui/Badge'
import { Card } from '../../ui/Card'
import { CodeBlock } from '../../ui/CodeBlock'
import { LevelBadge } from '../../ui/LevelBadge'

export function RealWorldCard({ item, compact = false }) {
  const [expanded, setExpanded] = useState(false)
  const looksLikeCode =
    item.example &&
    (item.example.includes('\n') ||
      item.example.includes('SELECT ') ||
      item.example.includes('def ') ||
      item.example.includes('.get(') ||
      item.example.includes('.merge(') ||
      item.example.includes('groupby(') ||
      item.example.includes('y_true') ||
      item.example.includes('CREATE INDEX') ||
      item.example.includes('LEFT JOIN'))

  const lang = item.example?.includes('SELECT') || item.example?.includes('CREATE INDEX') || item.example?.includes('LEFT JOIN')
    ? 'sql'
    : 'python'

  return (
    <Card
      hoverable
      spotlight
      className={`${compact ? 'p-4' : 'p-5'} h-full flex flex-col justify-between gap-3 group`}
      onMouseEnter={() => {
        if (!compact) setExpanded(true)
      }}
      onMouseLeave={() => {
        if (!compact) setExpanded(false)
      }}
    >
      <div className="space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Badge tone="cyan" icon={Briefcase}>
            {item.industry}
          </Badge>
          {item.level_hint ? <LevelBadge level={item.level_hint} short /> : null}
        </div>
        <div>
          <h3 className="text-sm font-semibold text-[var(--text)] leading-snug">
            {item.scenario_title}
          </h3>
          <p className="text-[11px] font-medium text-[var(--text-muted)] mt-0.5">{item.role}</p>
        </div>
        <p className="text-xs sm:text-[13px] text-[var(--text-muted)] leading-relaxed">
          {item.how_concept_is_used}
        </p>
      </div>

      {item.example ? (
        <div className="pt-2 border-t border-[var(--border)]">
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="w-full flex items-center justify-between text-[11px] font-medium text-[var(--accent-cyan)] cursor-pointer"
          >
            <span>{expanded ? 'Hide example' : 'Peek example'}</span>
            {expanded ? (
              <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
            )}
          </button>
          {expanded ? (
            <div className="mt-2.5 min-w-0">
              {looksLikeCode ? (
                <CodeBlock code={item.example} language={lang} showLineNumbers />
              ) : (
                <p className="rounded-xl bg-[var(--surface-2)] p-2.5 text-xs font-mono text-[var(--text)]">
                  {item.example}
                </p>
              )}
            </div>
          ) : null}
        </div>
      ) : null}
    </Card>
  )
}
