import { useEffect, useRef, useState } from 'react'
import { RotateCcw, SkipForward } from 'lucide-react'
import { useReducedMotion } from 'framer-motion'
import { RecallBrand } from '../pages/LandingPage'
import { Companion } from './Companion'
import { Sky } from './Sky'

function ramp(value, start, end) {
  const p = Math.min(1, Math.max(0, (value - start) / (end - start)))
  return p * p * (3 - 2 * p)
}

export function AuthStage({ children }) {
  const reduced = useReducedMotion()
  const [playing, setPlaying] = useState(() => !reduced)
  const stage = useRef(null)
  const pose = useRef({ hold: 0, pull: 0, walk: 0, ready: false })
  const active = playing && !reduced

  useEffect(() => {
    const root = stage.current
    const model = pose.current
    if (!active) {
      model.hold = model.pull = model.walk = 0
      return
    }
    // Wait briefly for the rig, but never lock sign-in behind a model download.
    const waitStart = performance.now()
    let start, frame
    function tick(now) {
      if (!model.ready && now - waitStart < 1350) {
        frame = requestAnimationFrame(tick)
        return
      }
      start ??= now
      const t = (now - start) / 1000
      const arrive = ramp(t, 0, .95)
      const pull = ramp(t, 1, 2.18)
      const release = ramp(t, 2.16, 2.95)
      model.walk = 1 - ramp(t, .34, .88)
      model.hold = ramp(t, .42, .98) * (1 - release)
      model.pull = pull
      const values = {
        approach: 1 - arrive,
        travel: 1 - pull,
        retreat: 1 - release,
        closed: 1 - ramp(t, 1.04, 2.27),
        content: ramp(t, 1.47, 2.18),
        strike: ramp(t, .76, 1.04) * (1 - ramp(t, 2.05, 2.44)),
        entry: ramp(t, 0, .36),
      }
      for (const [name, value] of Object.entries(values)) {
        root.style.setProperty('--' + name, value.toFixed(4))
      }
      if (t < 2.95) frame = requestAnimationFrame(tick)
      else setPlaying(false)
    }
    frame = requestAnimationFrame(tick)
    const skip = e => { if (e.key === 'Escape') setPlaying(false) }
    window.addEventListener('keydown', skip)
    return () => {
      cancelAnimationFrame(frame)
      window.removeEventListener('keydown', skip)
      root.removeAttribute('style')
    }
  }, [active])

  return (
    <main className="auth-cinema" data-theme="dark">
      <Sky />
      <header className="cinema-bar">
        <RecallBrand />
        {!reduced && (
          <button type="button" onClick={() => setPlaying(!playing)}>
            {active ? <SkipForward size={15} /> : <RotateCcw size={15} />}
            {active ? 'Skip intro' : 'Replay intro'}
          </button>
        )}
      </header>
      <div ref={stage} className={active ? 'docking playing' : 'docking'}>
        <div className="pilot">
          <Companion compact pose={pose} />
        </div>
        <section className="access-panel" onFocusCapture={() => setPlaying(false)}>
          <div className="panel-edge" aria-hidden="true" />
          <div className="auth-form-wrap">{children}</div>
        </section>
      </div>
    </main>
  )
}
