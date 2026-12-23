import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Coffee, Pause, Play, RotateCcw, Timer } from 'lucide-react'
import { PageTransition } from '../components/ui/PageTransition'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { TopicFields, field, subtle, linkStyle } from '../components/StudyTools'
import { useClock, useStudySettings, useStudyStore, useStudyTopics } from '../hooks/useStudyTools'
import { remaining, updateReminder, studyLink } from '../utils/studyTools'
import { LEVELS } from '../config/levels'
import { api } from '../services/api'
import { useToast } from '../context/useToast'

function clock(ms) {
  const s = Math.ceil(ms / 1000)
  return String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0')
}

export default function FocusPage() {
  const [params] = useSearchParams()
  const { data: topics, error, retry } = useStudyTopics()
  const [prefs] = useStudySettings()
  const [timer, setTimer] = useStudyStore('timer')
  const [rows, setRows] = useStudyStore('reminders')
  const { pushToast } = useToast()
  const [custom, setCustom] = useState('')
  const [saving, setSaving] = useState(false)
  const [settings, setSettings] = useState({
    topic: params.get('topic'), level: LEVELS[params.get('level')]?.id || prefs.level,
    minutes: /^[1-9]\d?$|^[12]\d\d$|^300$/.test(params.get('minutes')) ? Number(params.get('minutes')) : prefs.focus, rest: false, reminder: params.get('reminder'),
  })
  const now = useClock(250)
  const topic = topics?.find(t => t.topic_id === settings.topic) || topics?.[0]
  const draft = { ...settings, topic: topic?.topic_id || '', name: topic?.name }
  const item = timer || draft
  const { minutes, rest } = item
  const total = minutes * 60000
  const left = timer ? remaining(timer, now) : total
  const finished = left === 0
  const running = timer?.end != null && !finished
  const studied = Math.floor((total - left) / 60000)
  const pick = (minutes, rest = false) => setSettings({ ...draft, minutes, rest })
  const valid = Number.isInteger(minutes) && minutes >= 1 && minutes <= 300
  const reset = () => {
    setSettings({ topic: item.topic, level: item.level, minutes, rest, reminder: null })
    setTimer(null)
  }

  async function save() {
    setSaving(true)
    try {
      await api.logSession({ topic_id: item.topic, level: item.level, session_type: 'revision',
        duration_minutes: studied, notes: 'Focus Timer' })
      if (item.reminder && rows && finished) setRows(updateReminder(rows, item.reminder, 'completed'))
      reset()
      pushToast({ title: 'Saved ' + studied + ' min to Workspace', variant: 'success' })
    } catch (err) {
      pushToast({ title: 'Session not saved', description: err.message, variant: 'error' })
    } finally { setSaving(false) }
  }

  return <PageTransition className="mx-auto max-w-2xl space-y-5 text-[var(--text)]">
    <header>
      <h1 className="text-3xl font-bold">Focus Timer</h1>
      <p className={subtle + ' mt-2'}>Pick one topic. Work until the timer ends, then take a break.</p>
    </header>
    {error && <Button onClick={retry}>Reload topics</Button>}
    <Card className="p-5">
      <TopicFields topics={topics || []} value={item} disabled={!!timer || rest}
        change={next => setSettings({ ...next, reminder: null })} />
    </Card>
    <Card tone="ai" spotlight={false} className="p-5 sm:p-7 space-y-6 text-center">
      <p className="flex items-center justify-center gap-2 font-semibold text-[var(--accent-cyan)]">
        {rest ? <Coffee size={18}/> : <Timer size={18}/>}
        {rest ? 'Break' : item.name || 'Study'} {timer && !running && !finished && ' · Paused'}
      </p>
      <div className="mx-auto w-60 max-w-full aspect-square rounded-full p-2 shadow-xl"
        style={{background: 'conic-gradient(var(--accent-cyan) ' + (100 * (1-left/total)) + '%, var(--border-strong) 0)'}}>
        <div className="h-full rounded-full bg-[var(--surface-solid)] grid place-content-center">
          <div role="timer" className="text-5xl font-bold tabular-nums tracking-tight">{clock(left)}</div>
          <p className={subtle + ' mt-2'}>{rest ? 'Rest' : 'Active'} {clock(Math.floor((total-left)/1000)*1000)}</p>
        </div>
      </div>
      {finished && <p role="status" className="font-semibold">{rest ? 'Break over. Ready to study?' : 'Time is up! Save your session when you’re ready.'}</p>}
      {!timer && <>
        <div className="flex flex-wrap justify-center gap-2">
          {[[15,false],[25,false],[45,false],[60,false],[5,true],[15,true]].map(([m,b]) =>
            <Button key={m+'-'+b} size="sm" variant={minutes === m && rest === b ? 'primary':'secondary'}
              aria-pressed={minutes === m && rest === b} onClick={() => pick(m,b)}>{m} min{b && ' break'}</Button>)}
        </div>
        <form className="flex items-end justify-center gap-2" onSubmit={e => { e.preventDefault(); pick(Number(custom)) }}>
          <input type="number" className={field + ' max-w-40'} aria-label="Custom minutes" placeholder="Custom minutes"
            min="1" max="300" required value={custom} onChange={e=>setCustom(e.target.value)} />
          <Button type="submit" variant="secondary">Set</Button>
        </form>
      </>}
      <div className="flex flex-wrap justify-center gap-3">
        {!finished && <Button disabled={saving || !valid || (!rest && !item.topic)}
          onClick={() => {
            const at = Date.now()
            if (running) setTimer({ ...timer, left: remaining(timer, at), end: null })
            else setTimer({ ...item, end: at + left })
          }}>
          {running ? <Pause size={16}/> : <Play size={16}/>}
          {running ? 'Pause' : timer ? 'Resume' : rest ? 'Start break' : 'Start focus'}
        </Button>}
        {timer && !running && !rest && studied > 0 && <Button loading={saving} onClick={save}>Save {studied} min</Button>}
        {timer && <Button variant="secondary" disabled={saving} onClick={() => {
          if (rest || !studied || window.confirm('Discard this unsaved study time?')) reset()
        }}><RotateCcw size={16}/>Reset</Button>}
      </div>
      <p className={subtle}>The timer keeps running when you leave this page. Pause when you step away. Only whole study minutes you save count toward your progress.</p>
      {timer && !rest && <Link className={linkStyle} to={studyLink('/topics/' + encodeURIComponent(item.topic), item)}>Open study material</Link>}
    </Card>
  </PageTransition>
}