import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { ArrowRight, Brain, Code2, Cpu, Database, Network, Search, Server, Sparkles, Table2 } from 'lucide-react'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import { fadeUp, stagger } from '../motion/variants'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { MiniLevelChip } from '../components/ui/LevelBadge'
import { PageTransition } from '../components/ui/PageTransition'
import { SkeletonCard } from '../components/ui/Skeleton'
import { Tabs } from '../components/ui/Tabs'

const SUBJECT_ICON = {
  Programming: Code2,
  Data: Table2,
  'Machine Learning': Brain,
  Databases: Database,
  'Generative AI': Sparkles,
  'Computer Science': Cpu,
  'Backend Engineering': Server,
  'Deep Learning': Network,
}

export default function TopicsPage() {
  const navigate = useNavigate()
  const [search, setSearch] = useState('')
  const [subject, setSubject] = useState('All')

  const { data, error, loading, retry } = useAsync(() => api.getTopics(), [])
  const topics = useMemo(() => data?.topics || [], [data])

  const subjects = useMemo(() => {
    const unique = Array.from(new Set(topics.map((t) => t.subject)))
    return [{ id: 'All', label: 'All subjects' }, ...unique.map((s) => ({ id: s, label: s }))]
  }, [topics])

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    return topics.filter((t) => {
      const matchesSubject = subject === 'All' || t.subject === subject
      const matchesQuery =
        !q ||
        t.name.toLowerCase().includes(q) ||
        t.subject.toLowerCase().includes(q) ||
        t.description.toLowerCase().includes(q)
      return matchesSubject && matchesQuery
    })
  }, [topics, subject, search])

  return (
    <PageTransition className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[var(--text)]">
          Topic Library
        </h1>
        <p className="text-sm text-[var(--text-muted)]">
          Explore real-world applications and progress through Beginner, Intermediate, and Hard levels.
        </p>
      </header>

      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="relative w-full lg:max-w-sm">
          <Search
            className="pointer-events-none h-4 w-4 text-[var(--text-muted)] absolute left-3.5 top-1/2 -translate-y-1/2"
            aria-hidden="true"
          />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search topics or subjects..."
            aria-label="Search topics"
            className="w-full h-11 rounded-2xl border border-[var(--border)] bg-[var(--surface)] backdrop-blur-md pl-10 pr-4 text-sm text-[var(--text)] placeholder:text-[var(--text-muted)]/75 focus:border-[var(--accent-cyan)] focus:outline-none"
          />
        </div>

        <Tabs
          items={subjects}
          activeId={subject}
          onChange={setSubject}
          layoutId="topic-subject-pill"
          size="sm"
        />
      </div>

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {Array.from({ length: 4 }).map((_, i) => (
            <SkeletonCard key={i} rows={5} />
          ))}
        </div>
      ) : null}

      {!loading && error ? (
        <ErrorState title="Could not load topics" message={error} onRetry={retry} />
      ) : null}

      {!loading && !error && filtered.length === 0 ? (
        <EmptyState
          title="No matching topics"
          description="Try clearing your search query or switching to another subject filter."
          actionLabel="Reset filters"
          onAction={() => {
            setSearch('')
            setSubject('All')
          }}
        />
      ) : null}

      {!loading && !error && filtered.length > 0 ? (
        <motion.div
          key={`${subject}-${search}`}
          variants={stagger}
          initial="hidden"
          animate="visible"
          className="grid grid-cols-1 md:grid-cols-2 gap-5"
        >
          {filtered.map((topic) => {
            const Icon = SUBJECT_ICON[topic.subject] || Brain
            return (
              <motion.div key={topic.topic_id} variants={fadeUp}>
                <Card
                  hoverable
                  onClick={() => navigate(`/topics/${encodeURIComponent(topic.topic_id)}`)}
                  className="p-5 sm:p-6 h-full flex flex-col justify-between gap-5"
                >
                  <div className="space-y-3">
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-[var(--accent-cyan-soft)] text-[var(--accent-cyan)] border border-[var(--accent-cyan)]/25">
                        <Icon className="h-5 w-5" aria-hidden="true" />
                      </div>
                      <Badge tone="neutral">{topic.subject}</Badge>
                    </div>
                    <div>
                      <h2 className="text-lg font-semibold text-[var(--text)] leading-snug">
                        {topic.name}
                      </h2>
                      <p className="mt-1.5 text-sm text-[var(--text-muted)] leading-relaxed">
                        {topic.description}
                      </p>
                      {topic.where_used ? (
                        <p className="mt-2 text-xs text-[var(--accent-cyan)]">
                          Where used: <span className="text-[var(--text-muted)]">{topic.where_used}</span>
                        </p>
                      ) : null}
                    </div>
                  </div>

                  <div className="space-y-4 pt-3 border-t border-[var(--border)]">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex items-center gap-2" aria-label="Level mastery status">
                        {(topic.levels || []).map((lvl) => (
                          <MiniLevelChip key={lvl.level} levelStat={lvl} />
                        ))}
                      </div>
                      <span className="tabular-nums text-xs text-[var(--text-muted)]">
                        Latest:{' '}
                        <strong className="text-[var(--text)]">
                          {typeof topic.last_score === 'number' ? `${topic.last_score}%` : '—'}
                        </strong>
                      </span>
                    </div>

                    <Button
                      className="w-full"
                      size="md"
                      onClick={(e) => {
                        e.stopPropagation()
                        navigate(`/topics/${encodeURIComponent(topic.topic_id)}`)
                      }}
                    >
                      Open levels &amp; practice
                      <ArrowRight className="h-4 w-4" aria-hidden="true" />
                    </Button>
                  </div>
                </Card>
              </motion.div>
            )
          })}
        </motion.div>
      ) : null}
    </PageTransition>
  )
}
