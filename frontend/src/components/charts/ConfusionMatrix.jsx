export function ConfusionMatrix({ matrix }) {
  if (!Array.isArray(matrix) || matrix.length < 2) return null
  const cells = [
    { label: 'True Recalled (TN)', value: matrix[0][0], bg: 'var(--success-soft)', border: 'var(--success)' },
    { label: 'False Alarm (FP)', value: matrix[0][1], bg: 'var(--warning-soft)', border: 'var(--warning)' },
    { label: 'Missed Forgot (FN)', value: matrix[1][0], bg: 'var(--danger-soft)', border: 'var(--danger)' },
    { label: 'True Forgot (TP)', value: matrix[1][1], bg: 'var(--accent-cyan-soft)', border: 'var(--accent-cyan)' },
  ]
  return (
    <div className="grid grid-cols-2 gap-2.5 text-center text-xs tabular-nums" role="table" aria-label="Confusion matrix">
      {cells.map((c) => (
        <div
          key={c.label}
          className="rounded-xl border p-3"
          style={{ backgroundColor: c.bg, borderColor: c.border }}
        >
          <p className="text-[var(--text-muted)]">{c.label}</p>
          <p className="text-xl font-bold text-[var(--text)] mt-0.5">{c.value}</p>
        </div>
      ))}
    </div>
  )
}
