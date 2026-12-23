import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, RotateCcw, SkipForward } from 'lucide-react'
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
  const pose = useRef({ hold: 0, pull: 0, walk: 0, time: 0, wide: 0, ready: false })
  const active = playing && !reduced

  useEffect(() => {
    const root = stage.current
    const model = pose.current
    if (!active) {
      model.hold = model.pull = model.walk = model.wide = 0
      return
    }
    // Wait briefly for the rig, but never lock sign-in behind a model download.
    const waitStart = performance.now()
    let start, frame
    function tick(now) {
      if (!model.ready) {
        if (now - waitStart < 3000) frame = requestAnimationFrame(tick)
        else setPlaying(false)
        return
      }
      start ??= now
      const t = (now - start) / 1000
      const pull = ramp(t, 2.15, 3.23)
      const release = ramp(t, 3.25, 4.1)
      // Stay wide for three planted steps, then reach, draw and release.
      model.time = Math.min(t, 1.88)
      model.walk = 1 - ramp(t, 1.55, 1.94)
      model.wide = 1 - release
      model.hold = ramp(t, 1.65, 2.14) * (1 - ramp(t, 3.22, 3.73))
      model.pull = pull
      const values = {
        approach: 1 - model.time / 1.88,
        travel: 1 - pull,
        retreat: model.wide,
        closed: 1 - ramp(t, 2.15, 3.32),
        content: ramp(t, 2.47, 3.25),
        strike: ramp(t, 1.95, 2.17) * (1 - ramp(t, 3.05, 3.38)),
        entry: ramp(t, 0, .18),
      }
      for (const [name, value] of Object.entries(values)) {
        root.style.setProperty('--' + name, value.toFixed(4))
      }
      if (t < 4.1) frame = requestAnimationFrame(tick)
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
        <RecallBrand to="/welcome" />
        <Link className="back-home" to="/welcome"><ArrowLeft size={17} /> Back to home</Link>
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
