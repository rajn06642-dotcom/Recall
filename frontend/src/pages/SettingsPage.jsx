import { Link } from 'react-router-dom'
import { Bell, Check, CircleHelp, Moon, RotateCcw, Sun, Timer, UserRound } from 'lucide-react'
import { useAuth } from '../context/useAuth'
import { useTheme } from '../context/useTheme'
import { useStudySettings } from '../hooks/useStudyTools'
import { LEVELS, LEVEL_ORDER } from '../config/levels'
import { field, subtle, linkStyle } from '../components/StudyTools'
import { PageTransition } from '../components/ui/PageTransition'
import { Card } from '../components/ui/Card'
import { Button } from '../components/ui/Button'

function Duration({ label, value, change }) {
  return <label className="block text-sm font-medium">{label}
    <select className={field} value={value} onChange={e => change(Number(e.target.value))}>
      {[5, 10, 15, 20, 25, 30, 45, 60, 90].map(n => <option key={n} value={n}>{n} minutes</option>)}
    </select>
  </label>
}

export default function SettingsPage() {
  const { student } = useAuth()
  const { theme, setTheme } = useTheme()
  const [prefs, save] = useStudySettings()
  const update = changes => save({ ...prefs, ...changes })

  return <PageTransition className="mx-auto max-w-3xl space-y-5 text-[var(--text)]">
    <header className="space-y-2">
      <h1 className="text-3xl font-bold">Settings</h1>
      <p className={subtle}>Changes save automatically in this browser.</p>
    </header>
    <Card className="p-5 flex flex-wrap items-center justify-between gap-4">
      <div className="flex items-center gap-3 min-w-0">
        <UserRound className="shrink-0 text-[var(--accent-cyan)]" />
        <div className="min-w-0 [overflow-wrap:anywhere]">
          <h2 className="font-semibold">{student.name}</h2>
          <p className={subtle}>{student.email}</p>
        </div>
      </div>
      <Link className={linkStyle} to="/help"><CircleHelp size={16}/>Help &amp; account data</Link>
    </Card>
    <Card className="p-5 space-y-4">
      <h2 className="text-lg font-semibold">Appearance</h2>
      <div className="grid grid-cols-2 gap-3">
        {['light', 'dark'].map(mode => (
          <button key={mode} type="button" aria-pressed={mode === theme} onClick={() => setTheme(mode)}
            className="flex items-center gap-2 rounded-xl border border-[var(--border-strong)] bg-[var(--surface-2)] p-3 capitalize cursor-pointer aria-pressed:border-[var(--accent-violet)] aria-pressed:bg-[var(--accent-violet-soft)]">
            {mode === 'dark' ? <Moon size={18}/> : <Sun size={18}/>} {mode}
            {mode === theme && <Check size={16} className="ml-auto"/>}
          </button>
        ))}
      </div>
      <p className={subtle}>This theme applies to everyone using Recall in this browser.</p>
    </Card>
    <Card className="p-5 space-y-5">
      <div>
        <h2 className="flex items-center gap-2 text-lg font-semibold"><Timer size={20}/>Study preferences</h2>
        <p className={subtle}>These choices apply to your next timer or reminder. Existing sessions stay the same.</p>
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        <label className="text-sm font-medium">Starting level
          <select className={field} value={prefs.level} onChange={e => update({ level: e.target.value })}>
            {LEVEL_ORDER.map(id => <option key={id} value={id}>{LEVELS[id].label}</option>)}
          </select>
        </label>
        <Duration label="Focus timer" value={prefs.focus} change={focus => update({ focus })} />
        <Duration label="Revision reminder" value={prefs.revision} change={revision => update({ revision })} />
      </div>
      <div className="flex items-center justify-between gap-4 border-t border-[var(--border)] pt-5">
        <div>
          <h3 className="flex gap-2 items-center font-semibold"><Bell size={17}/>Revision alerts</h3>
          <p className={subtle}>Show a banner in Recall when a review is due. Turning it off keeps your reminders.</p>
        </div>
        <button role="switch" type="button" aria-label="Revision alerts" aria-checked={prefs.alerts}
          onClick={() => update({ alerts: !prefs.alerts })}
          className="shrink-0 cursor-pointer rounded-full p-1 w-12 bg-slate-500 aria-checked:bg-indigo-600">
          <span className={'block h-5 w-5 rounded-full bg-white transition-transform ' + (prefs.alerts ? 'translate-x-5' : '')}/>
        </button>
      </div>
      <Button size="sm" variant="secondary" onClick={() => save(null)}><RotateCcw size={15}/>Reset study preferences</Button>
    </Card>
  </PageTransition>
}