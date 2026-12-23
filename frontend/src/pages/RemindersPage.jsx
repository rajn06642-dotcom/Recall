import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Bell, Plus, Trash2, Timer } from 'lucide-react'
import { PageTransition } from '../components/ui/PageTransition'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Modal } from '../components/ui/Modal'
import { TopicFields, field, subtle, linkStyle } from '../components/StudyTools'
import { useClock, useStudySettings, useStudyStore, useStudyTopics } from '../hooks/useStudyTools'
import { addDays, localDate, pending, updateReminder, studyLink } from '../utils/studyTools'
import { LEVELS } from '../config/levels'

const dayKey = ms => localDate(ms).slice(0,10)
const dateTime = new Intl.DateTimeFormat(undefined, {dateStyle:'medium',timeStyle:'short'})

export default function RemindersPage() {
  const [params, setParams] = useSearchParams()
  const [stored, save] = useStudyStore('reminders')
  const rows = stored || []
  const [prefs] = useStudySettings()
  const [timer] = useStudyStore('timer')
  const { data: topics, error, retry } = useStudyTopics()
  const [open,setOpen] = useState(params.has('topic'))
  const [filter,setFilter] = useState('All')
  const [search,setSearch] = useState('')
  const [day,setDay] = useState('')
  const [message,setMessage] = useState('')
  const now = useClock()
  const [value,change] = useState(() => ({
    topic:params.get('topic'), level:LEVELS[params.get('level')]?.id || prefs.level,
    when: new Date(params.get('date') + 'T18:00').getTime() > Date.now()
      ? params.get('date') + 'T18:00' : localDate(Date.now()+3600000), minutes:prefs.revision, repeat:0,
  }))
  const topic = topics?.find(t => t.topic_id === value.topic) || topics?.[0]
  const active = rows.filter(pending)
  const due = active.filter(r => r.due <= now)
  const filtered = rows.filter(r =>
    (!day || dayKey(r.due) === day) && r.name.toLowerCase().includes(search.trim().toLowerCase()) &&
    (filter === 'All' || filter.toLowerCase() === r.status || (filter === 'Completed' && r.status === 'skipped')))
  const update = (r, action) => save(updateReminder(rows,r.id,action))

  function close() {
    setOpen(false)
    if (params.has('topic')) setParams({}, { replace: true })
  }

  function create(e) {
    e.preventDefault()
    const due = new Date(value.when).getTime()
    if (!Number.isFinite(due) || due <= Date.now() || localDate(due) !== value.when) {
      setMessage('Choose a valid time in the future.')
      return
    }
    if (!save([...rows, {id: crypto.randomUUID?.() || String(Date.now()), topic: topic.topic_id, name: topic.name, level:value.level,
      due, anchor:due, repeat:Number(value.repeat), minutes:Number(value.minutes), status:'scheduled'}])) return
    close()
    setFilter('All')
    setDay('')
    setSearch('')
  }

  function group(title, list) {
    if (!list.length) return null
    return <section className="space-y-3">
      <h2 className="text-lg font-semibold">{title} ({list.length})</h2>
      {list.map(r => <Card key={r.id} className="flex flex-wrap items-center justify-between gap-4 p-4 sm:p-5">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <strong>{r.name}</strong>
            <span className="text-xs rounded-full px-2 py-1 bg-[var(--surface-2)] text-[var(--accent-cyan)]">{LEVELS[r.level].label}</span>
            <span className="text-xs capitalize">{r.status}</span>
          </div>
          <p className={subtle}>{dateTime.format(r.due)} · {r.minutes} min{r.repeat === 1 ? ' · Daily' : r.repeat === 7 ? ' · Weekly' : ''}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {pending(r) && <>
            <Link className={linkStyle} to={timer ? '/focus' : studyLink('/focus',r)+'&minutes='+r.minutes+'&reminder='+r.id}>
              <Timer size={15}/>{timer ? 'View timer' : 'Start revision'}
            </Link>
            <Button size="sm" onClick={() => update(r,'completed')}>Done</Button>
            {[['10m','+10 min'],['1h','+1 hr'],['tomorrow','Tomorrow'],['skipped','Skip'],['paused','Pause']].map(([key,label]) =>
              <Button key={key} size="sm" variant="ghost" onClick={()=>update(r,key)}>{label}</Button>)}
          </>}
          {r.status === 'paused' && <Button size="sm" onClick={() => update(r,'scheduled')}>Resume</Button>}
          <Button size="sm" variant="ghost" aria-label={'Delete reminder for '+r.name}
            onClick={()=>{ if(window.confirm('Delete this reminder?')) update(r,'delete') }}>
            <Trash2 size={16} className="text-[var(--danger)]"/>
          </Button>
        </div>
      </Card>)}
    </section>
  }

  return <PageTransition className="space-y-6 text-[var(--text)]">
    <header className="flex flex-wrap items-center justify-between gap-4">
      <div className="space-y-2">
        <p className="flex items-center gap-2 text-sm text-[var(--accent-cyan)]"><Bell size={16}/> {due.length} due · {active.length-due.length} upcoming</p>
        <h1 className="text-3xl font-bold">Revision Reminders</h1>
        <p className={subtle}>{prefs.alerts ? 'Alerts appear in Recall on this browser.' : <Link className="underline" to="/settings">Alerts are off. Change in Settings.</Link>} Times are shown in {Intl.DateTimeFormat().resolvedOptions().timeZone}.</p>
      </div>
      <Button onClick={()=>{setOpen(true);setMessage('');change({...value,level:prefs.level,minutes:prefs.revision,repeat:0,when:localDate(Date.now()+3600000)})}}><Plus size={16}/>New reminder</Button>
    </header>
    <div className="grid grid-cols-7 gap-1 sm:gap-3">
      {Array.from({length:7},(_,i)=>{
        const d = new Date(addDays(now,i))
        const key = dayKey(d.getTime())
        const count = active.filter(r=>dayKey(r.due)===key).length
        return <button type="button" key={key} aria-pressed={day===key} onClick={()=>setDay(day===key?'':key)}
          className={'rounded-xl border py-3 space-y-1 '+(day===key?'border-[var(--accent-cyan)] bg-[var(--accent-violet-soft)]':'border-[var(--border)] bg-[var(--surface)]')}>
          <span className="block text-[10px] sm:text-xs uppercase text-[var(--text-muted)]">{i===0?'Today':d.toLocaleDateString(undefined,{weekday:'short'})}</span>
          <strong className="block text-lg">{d.getDate()}</strong>
          <span className="block text-xs text-[var(--accent-cyan)]">{count || '–'}</span>
        </button>
      })}
    </div>
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div className="flex flex-wrap gap-1">
        {['All','Scheduled','Snoozed','Paused','Completed'].map(f=>
          <Button key={f} size="sm" aria-pressed={filter===f} variant={filter===f?'primary':'ghost'}
            onClick={()=>{setFilter(f);if(f==='All')setDay('')}}>{f}</Button>)}
      </div>
      <input type="search" aria-label="Search topic" placeholder="Search topic..." className={field+' sm:max-w-60'}
        value={search} onChange={e=>setSearch(e.target.value)}/>
    </div>
    {!filtered.length && <Card className="p-8 text-center">
      <Bell className="mx-auto mb-3 text-[var(--accent-cyan)]"/>
      <h2 className="font-semibold">{rows.length ? 'No matching reminders' : 'When would you like to study?'}</h2>
      <p className={subtle}>{rows.length ? 'Try another day or clear your filters.' : 'Choose New reminder to set a time for your next review.'}</p>
    </Card>}
    {group('Due now',filtered.filter(r=>pending(r)&&r.due<=now))}
    {group('Upcoming',filtered.filter(r=>pending(r)&&r.due>now).sort((a,b)=>a.due-b.due))}
    {group('Paused',filtered.filter(r=>r.status==='paused'))}
    {group('Completed & skipped',filtered.filter(r=>['completed','skipped'].includes(r.status)).reverse())}
    <p className={subtle}>Done clears the reminder. Save your study time in Focus Timer or Workspace to update your progress.</p>
    <Modal open={open} onClose={close} title="New reminder">
      <form onSubmit={create} className="space-y-4 text-sm text-[var(--text)]">
        <TopicFields topics={topics||[]} value={{...value,topic:topic?.topic_id||''}} change={change}/>
        {error && <Button onClick={retry}>Reload topics</Button>}
        <label className="block">Local date and time
          <input required type="datetime-local" className={field} value={value.when} onChange={e=>change({...value,when:e.target.value})}/>
        </label>
        <div className="grid grid-cols-2 gap-3">
          <label>Minutes<input required type="number" min="1" max="300" className={field} value={value.minutes} onChange={e=>change({...value,minutes:e.target.value})}/></label>
          <label>Repeat<select className={field} value={value.repeat} onChange={e=>change({...value,repeat:e.target.value})}>
            <option value="0">Once</option><option value="1">Daily</option><option value="7">Weekly</option>
          </select></label>
        </div>
        {message && <p role="alert">{message}</p>}
        <Button type="submit" disabled={!topic}>Save reminder</Button>
      </form>
    </Modal>
  </PageTransition>
}