export function ConfusionMatrix({ matrix }) {
  if (!Array.isArray(matrix) || matrix.length < 2) return null
  // Backend labels=[0 (Forgot), 1 (Recalled)]:
  // [0][0] = True Forgot, [0][1] = False Recalled, [1][0] = Missed Forgot, [1][1] = True Recalled
  const cells = [
    { label: 'True Forgot (Class 0)', value: matrix[0][0], bg: 'var(--accent-cyan-soft)', border: 'var(--accent-cyan)' },
    { label: 'False Recalled (FP)', value: matrix[0][1], bg: 'var(--warning-soft)', border: 'var(--warning)' },
    { label: 'Missed Forgot (FN)', value: matrix[1][0], bg: 'var(--danger-soft)', border: 'var(--danger)' },
    { label: 'True Recalled (Class 1)', value: matrix[1][1], bg: 'var(--success-soft)', border: 'var(--success)' },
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
