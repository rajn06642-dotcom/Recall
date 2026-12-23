import { Link } from 'react-router-dom'
import { BellPlus, Brain, Timer, ArrowRight } from 'lucide-react'
import { LEVELS } from '../config/levels'
import { PageTransition } from '../components/ui/PageTransition'
import { Card } from '../components/ui/Card'
import { ErrorState } from '../components/ui/ErrorState'
import { SkeletonCard } from '../components/ui/Skeleton'
import { linkStyle, subtle } from '../components/StudyTools'
import { useStudyTopics } from '../hooks/useStudyTools'
import { studyOrder, studyLink } from '../utils/studyTools'
import { formatDueLabel } from '../utils/format'

function reviewLabel(item) {
  const due = formatDueLabel(item.next_review_at)
  if (due === 'Due today' || due.endsWith('overdue')) return 'Review today'
  return due === 'Tomorrow' ? 'Review tomorrow' : 'Review on ' + due
}

export default function LearningPredictorPage() {
  const { data, loading, error, retry } = useStudyTopics()
  const rows = studyOrder(data || [])
  const first = rows[0]
  const count = new Set(rows.map(item => item.topic)).size
  return <PageTransition className="mx-auto max-w-5xl space-y-6 text-[var(--text)]">
    <header className="space-y-2">
      <h1 className="text-3xl font-bold">Learning Predictor</h1>
      <p className={subtle}>Find out which lessons you might forget first and when to practise them.</p>
    </header>
    {loading ? <SkeletonCard rows={5}/> : error ?
      <ErrorState title="Could not load your topics" message={error} onRetry={retry}/> :
      !first ? <Card className="p-8 text-center space-y-4">
        <Brain size={40} className="mx-auto text-[var(--accent-cyan)]"/>
        <h2 className="text-xl font-semibold">Let’s start with one lesson</h2>
        <p className={subtle}>Take a quiz or save a study session. Then you’ll see what to review here.</p>
        <Link className={linkStyle} to="/topics">Choose a topic <ArrowRight size={16}/></Link>
      </Card> : <>
        <Card tone="ai" className="p-6 sm:p-8 space-y-4">
          <div className="flex flex-wrap items-center gap-2 text-[var(--accent-cyan)] font-semibold">
            <Brain size={20}/> {reviewLabel(first)}
          </div>
          <h2 className="text-2xl font-bold">{first.name} · {LEVELS[first.level].label}</h2>
          <p className={subtle}>
            {rows.length > 1 ? 'This lesson has the lowest chance of recall. ' : ''}
            You last practised {first.days_since_revision === 0 ? 'today' : first.days_since_revision === 1 ? 'yesterday' : first.days_since_revision + ' days ago'}.
            {' '}Try explaining one idea from memory, then check your notes.
          </p>
          <div className="flex flex-wrap gap-3">
            <Link className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 text-white font-semibold px-4 py-2 text-sm hover:bg-indigo-500"
              to={studyLink('/focus', first) + '&minutes=15'}><Timer size={16}/>Focus for 15 min</Link>
            <Link className={linkStyle} to={studyLink('/reminders', first) + '&date=' + first.next_review_at}><BellPlus size={16}/>Set reminder</Link>
          </div>
        </Card>
        <section className="space-y-3">
          <h2 className="text-xl font-semibold">What might I remember today?</h2>
          <p className={subtle}>A longer bar means a better chance of remembering an answer. These are estimates based on your practice, not quiz grades.</p>
          <Card className="px-5 divide-y divide-[var(--border)]">
            {rows.map(item => <Link key={item.topic + item.level} to={studyLink('/retention', item)}
              className="grid md:grid-cols-[1.2fr_1fr_1fr] items-center gap-3 py-5 hover:text-[var(--accent-cyan)]">
              <div><strong>{item.name}</strong><p className={subtle}>{LEVELS[item.level].label}</p></div>
              <div className="flex gap-3 items-center">
                <div className="h-3 grow rounded-full bg-[var(--border-strong)]">
                  <div className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-cyan-400" style={{width:item.retention_estimate+'%'}}/>
                </div>
                <strong className="tabular-nums">{item.retention_estimate}%</strong>
              </div>
              <span className="inline-flex items-center gap-2 md:justify-end text-sm">{reviewLabel(item)} <ArrowRight size={16}/></span>
            </Link>)}
          </Card>
          <p className={subtle}>You’ve practised {count} of {data.length} topics. Select a lesson to see how your memory might change over the next week.</p>
        </section>
      </>}
  </PageTransition>
}