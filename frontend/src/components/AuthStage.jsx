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
  const [scene, setScene] = useState('loading')
  const stage = useRef(null)
  const pose = useRef({ hold: 0, pull: 0, walk: 0, time: 0, wide: 0 })
  const active = playing && !reduced && scene !== 'failed'

  useEffect(() => {
    const root = stage.current
    const model = pose.current
    if (!active) {
      model.hold = model.pull = model.walk = model.wide = 0
      return
    }
    const skip = e => { if (e.key === 'Escape') setPlaying(false) }
    window.addEventListener('keydown', skip)
    if (scene !== 'ready') return () => window.removeEventListener('keydown', skip)

    // Count visible animation time only. A slow GPU or background tab must
    // not jump straight from the first step to the panel opening.
    let last, frame, t = 0
    function tick(now) {
      if (document.hidden) {
        last = undefined
        return
      }
      if (last !== undefined) t += Math.min(0.1, (now - last) / 1000)
      last = now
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
    function resume() {
      cancelAnimationFrame(frame)
      last = undefined
      if (!document.hidden) frame = requestAnimationFrame(tick)
    }
    document.addEventListener('visibilitychange', resume)
    resume()
    return () => {
      cancelAnimationFrame(frame)
      document.removeEventListener('visibilitychange', resume)
      window.removeEventListener('keydown', skip)
      root.removeAttribute('style')
    }
  }, [active, scene])

  return (
    <main className="auth-cinema" data-theme="dark">
      <Sky />
      <header className="cinema-bar">
        <RecallBrand to="/welcome" />
        <Link className="back-home" to="/welcome"><ArrowLeft size={17} /> Back to home</Link>
        {!reduced && scene !== 'failed' && (
          <button type="button" onClick={() => setPlaying(!playing)}>
            {active ? <SkipForward size={15} /> : <RotateCcw size={15} />}
            {active ? 'Skip intro' : 'Replay intro'}
          </button>
        )}
      </header>
      <div ref={stage} className={active ? 'docking playing' : 'docking'}>
        {active && scene === 'loading' && (
          <button type="button" className="intro-loading" onClick={() => setPlaying(false)}>
            Loading Flora... <span>Skip intro</span>
          </button>
        )}
        <div className="pilot">
          <Companion compact pose={pose} onSceneStatus={setScene} />
        </div>
        <section className="access-panel" onFocusCapture={() => setPlaying(false)}>
          <div className="panel-edge" aria-hidden="true" />
          <div className="auth-form-wrap">{children}</div>
        </section>
      </div>
    </main>
  )
}
