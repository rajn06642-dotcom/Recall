import { Info, ShieldCheck } from 'lucide-react'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import { CalibrationChart } from '../components/charts/CalibrationChart'
import { ConfusionMatrix } from '../components/charts/ConfusionMatrix'
import { FeatureImportanceBars } from '../components/charts/FeatureImportanceBars'
import { Badge } from '../components/ui/Badge'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { PageTransition } from '../components/ui/PageTransition'
import { PageSkeleton } from '../components/ui/Skeleton'

export default function EvaluationPage() {
  const { data, error, loading, retry } = useAsync(async () => {
    const [model, system] = await Promise.all([
      api.getEvaluationModel(),
      api.getEvaluationSystem(),
    ])
    return { model, system }
  }, [])

  const model = data?.model
  const system = data?.system
  const h = model?.baselines?.forgetting_curve_heuristic
  const lr = model?.baselines?.logistic_regression

  return (
    <PageTransition className="space-y-6">
      <header className="space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="cyan" icon={ShieldCheck}>Objective 5 · System evaluation</Badge>
          {model?.synthetic_only ? <Badge tone="warning">Synthetic data only</Badge> : null}
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[var(--text)]">
          Evaluation &amp; Transparency
        </h1>
        <p className="text-sm text-[var(--text-muted)]">
          Live metrics read directly from <code>GET /evaluation/model</code> and <code>GET /evaluation/system</code>.
        </p>
      </header>

      {loading ? <PageSkeleton /> : null}
      {!loading && error ? <ErrorState title="Could not load evaluation metrics" message={error} onRetry={retry} /> : null}

      {!loading && !error && model?.available === false ? (
        <EmptyState
          icon={ShieldCheck}
          title="Model metrics not available yet"
          description={model.message || 'Train the ML model to generate metrics.json before viewing evaluation results.'}
        />
      ) : null}

      {!loading && !error && model?.available !== false && model ? (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card tone="analytic" className="p-5">
              <p className="text-xs uppercase tracking-wider text-[var(--text-muted)]">Model Accuracy</p>
              <p className="mt-2 text-2xl font-bold tabular-nums text-[var(--text)]">{(model.accuracy * 100).toFixed(1)}%</p>
              <p className="text-xs text-[var(--text-muted)] mt-1">{model.test_rows} held-out rows</p>
            </Card>
            <Card tone="analytic" className="p-5">
              <p className="text-xs uppercase tracking-wider text-[var(--text-muted)]">Macro F1</p>
              <p className="mt-2 text-2xl font-bold tabular-nums text-[var(--text)]">{model.f1_macro.toFixed(3)}</p>
              <p className="text-xs text-[var(--text-muted)] mt-1">
                Forgot: {model.f1_forgot_class?.toFixed(3) ?? '—'} · Recall: {model.f1_recalled_class?.toFixed(3) ?? '—'}
              </p>
            </Card>
            <Card tone="analytic" className="p-5">
              <p className="text-xs uppercase tracking-wider text-[var(--text-muted)]">ROC-AUC &amp; Brier</p>
              <p className="mt-2 text-2xl font-bold tabular-nums text-[var(--accent-cyan)]">
                {model.roc_auc != null ? model.roc_auc.toFixed(3) : '—'}
              </p>
              <p className="text-xs text-[var(--text-muted)] mt-1">
                Brier: {model.brier_score?.toFixed(3) ?? '—'} · Forgot Recall:{' '}
                {model.forgot_recall != null ? `${(model.forgot_recall * 100).toFixed(1)}%` : `${(model.recall * 100).toFixed(1)}%`}
              </p>
            </Card>
            <Card tone="analytic" className="p-5">
              <p className="text-xs uppercase tracking-wider text-[var(--text-muted)]">Quiz Bank Check</p>
              <p className="mt-2 text-2xl font-bold tabular-nums text-[var(--success)]">
                {system?.quiz_validation_summary?.valid_questions ?? 0}/{system?.quiz_validation_summary?.total_seed_questions ?? 0}
              </p>
              <p className="text-xs text-[var(--text-muted)] mt-1">Valid single/multi answer keys</p>
            </Card>
          </div>

          <Card tone="analytic" className="p-5 sm:p-6 space-y-4">
            <div>
              <h2 className="text-base font-semibold text-[var(--text)]">Baseline comparison</h2>
              <p className="text-xs text-[var(--text-muted)]">{model.split_description}</p>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left border-collapse">
                <thead>
                  <tr className="border-b border-[var(--border)] text-xs text-[var(--text-muted)]">
                    <th className="py-2 pr-4">Model</th>
                    <th className="py-2 px-3">ROC-AUC</th>
                    <th className="py-2 px-3">PR-AUC</th>
                    <th className="py-2 px-3">Brier</th>
                    <th className="py-2 px-3">ECE</th>
                    <th className="py-2 px-3">Accuracy</th>
                    <th className="py-2 px-3">F1 Macro</th>
                  </tr>
                </thead>
                <tbody className="tabular-nums">
                  {model.models && Object.keys(model.models).length > 0 ? (
                    Object.entries(model.models).map(([name, m]) => {
                      const isPrimary = name === model.primary_model || name === model.selected_model
                      return (
                        <tr key={name} className={isPrimary ? 'bg-[var(--accent-cyan-soft)]' : 'border-b border-[var(--border)]/50'}>
                          <td className={`py-2.5 pr-4 ${isPrimary ? 'font-semibold text-[var(--accent-cyan)]' : 'font-medium text-[var(--text)]'}`}>
                            {name}{isPrimary ? ' (selected)' : ''}
                          </td>
                          <td className="py-2.5 px-3">{m.roc_auc != null ? m.roc_auc.toFixed(3) : '—'}</td>
                          <td className="py-2.5 px-3">{m.pr_auc != null ? m.pr_auc.toFixed(3) : '—'}</td>
                          <td className="py-2.5 px-3">{m.brier_score != null ? m.brier_score.toFixed(3) : '—'}</td>
                          <td className="py-2.5 px-3">{m.ece != null ? m.ece.toFixed(3) : '—'}</td>
                          <td className="py-2.5 px-3">{m.accuracy != null ? m.accuracy.toFixed(3) : '—'}</td>
                          <td className="py-2.5 px-3">{m.f1_macro != null ? m.f1_macro.toFixed(3) : '—'}</td>
                        </tr>
                      )
                    })
                  ) : (
                    <>
                      {h ? (
                        <tr className="border-b border-[var(--border)]/50">
                          <td className="py-2.5 pr-4 font-medium text-[var(--text)]">Forgetting-curve heuristic</td>
                          <td className="py-2.5 px-3">{h.roc_auc?.toFixed(3) ?? '—'}</td>
                          <td className="py-2.5 px-3">—</td>
                          <td className="py-2.5 px-3">{h.brier_score?.toFixed(3) ?? '—'}</td>
                          <td className="py-2.5 px-3">{h.ece?.toFixed(3) ?? '—'}</td>
                          <td className="py-2.5 px-3">{h.accuracy?.toFixed(3) ?? '—'}</td>
                          <td className="py-2.5 px-3">{h.f1_macro?.toFixed(3) ?? '—'}</td>
                        </tr>
                      ) : null}
                      {lr ? (
                        <tr className="border-b border-[var(--border)]/50">
                          <td className="py-2.5 pr-4 font-medium text-[var(--text)]">Logistic Regression</td>
                          <td className="py-2.5 px-3">{lr.roc_auc?.toFixed(3) ?? '—'}</td>
                          <td className="py-2.5 px-3">—</td>
                          <td className="py-2.5 px-3">{lr.brier_score?.toFixed(3) ?? '—'}</td>
                          <td className="py-2.5 px-3">{lr.ece?.toFixed(3) ?? '—'}</td>
                          <td className="py-2.5 px-3">{lr.accuracy?.toFixed(3) ?? '—'}</td>
                          <td className="py-2.5 px-3">{lr.f1_macro?.toFixed(3) ?? '—'}</td>
                        </tr>
                      ) : null}
                    </>
                  )}
                </tbody>
              </table>
            </div>
          </Card>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card tone="analytic" className="p-5 sm:p-6 space-y-4">
              <h2 className="text-base font-semibold text-[var(--text)]">Probability calibration</h2>
              <CalibrationChart bins={model.calibration_bins || []} />
            </Card>
            <Card tone="analytic" className="p-5 sm:p-6 space-y-4">
              <h2 className="text-base font-semibold text-[var(--text)]">Confusion matrix &amp; runtime</h2>
              <ConfusionMatrix matrix={model.confusion_matrix} />
              <div className="text-xs text-[var(--text-muted)] space-y-1 pt-2 border-t border-[var(--border)]">
                <p><strong>Model version:</strong> {model.model_version || model.version || '—'} · <strong>Evaluated:</strong> {(model.trained_at_utc || model.trained_at || '').slice(0, 10) || '—'}</p>
                <p><strong>Dataset:</strong> {model.total_rows ?? '—'} synthetic rows ({model.train_students ?? '—'}/{model.val_students ?? '—'}/{model.test_students ?? '—'} disjoint learners)</p>
                <p><strong>LLM provider:</strong> {system?.llm_provider || 'mock'} · <strong>Model loaded:</strong> {system?.model_loaded ? 'yes' : 'no'}</p>
                <p><strong>DB backend:</strong> {system?.db_backend || 'sqlite'} · <strong>Demo mode:</strong> {system?.demo_mode ? 'enabled' : 'disabled'}</p>
              </div>
            </Card>
          </div>

          <Card tone="analytic" className="p-5 sm:p-6 space-y-4">
            <h2 className="text-base font-semibold text-[var(--text)]">Feature importance ({model?.selected_model || model?.model_name || 'Selected Model'})</h2>
            <FeatureImportanceBars features={(model.feature_importance || []).slice(0, 7)} />
          </Card>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card spotlight={false} className="p-5 space-y-2 text-xs text-[var(--text-muted)]">
              <h2 className="text-sm font-semibold text-[var(--text)]">How to read these numbers</h2>
              <p><strong>Recall (forgot)</strong> measures how many genuinely forgotten cases were flagged before a gap.</p>
              <p><strong>Precision</strong> measures how often a high-risk warning matched a simulated lapse.</p>
              <p><strong>Brier score</strong> measures probability calibration (lower is better; 0 is perfect).</p>
            </Card>

            <Card spotlight={false} className="p-5 border border-[var(--warning)]/30 bg-[var(--warning-soft)]/50">
              <div className="flex items-start gap-3">
                <Info className="h-5 w-5 text-[var(--warning)] shrink-0 mt-0.5" aria-hidden="true" />
                <div className="space-y-1.5 text-xs">
                  <p className="font-semibold text-[var(--text)]">Honest limitations</p>
                  <p className="text-[var(--text)]">
                    Model trained on synthetic and public educational data. Not validated on real students.
                  </p>
                  <ul className="list-disc pl-4 text-[var(--text-muted)] space-y-1">
                    {(model.limitations || []).slice(0, 3).map((line) => <li key={line}>{line}</li>)}
                  </ul>
                </div>
              </div>
            </Card>
          </div>
        </>
      ) : null}
    </PageTransition>
  )
}
