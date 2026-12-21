export function QuestionTimerRing({ seconds = 0, limit = 30 }) {
  const size = 44
  const stroke = 3.5
  const r = (size - stroke) / 2
  const circumference = 2 * Math.PI * r
  const remaining = Math.max(0, limit - seconds)
  const progress = Math.max(0, Math.min(1, remaining / limit))
  const offset = circumference - progress * circumference
  const ringColor =
    remaining <= 5 ? 'var(--danger)' : remaining <= 10 ? 'var(--warning)' : 'var(--accent-cyan)'

  return (
    <div
      className="relative inline-flex items-center justify-center shrink-0"
      style={{ width: size, height: size }}
      title={`${remaining}s remaining for this question`}
      aria-label={`${remaining} seconds remaining`}
    >
      <svg width={size} height={size} className="-rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke="var(--border-strong)"
          strokeOpacity="0.4"
          strokeWidth={stroke}
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={ringColor}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          style={{ transition: 'stroke-dashoffset 0.35s linear, stroke 0.2s ease' }}
        />
      </svg>
      <span
        className="absolute text-[11px] font-bold tabular-nums"
        style={{ color: remaining <= 5 ? 'var(--danger)' : 'var(--text)' }}
      >
        {remaining}s
      </span>
    </div>
  )
}
