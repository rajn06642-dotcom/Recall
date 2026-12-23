import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, RotateCcw, SkipForward } from 'lucide-react'
import { useReducedMotion } from 'framer-motion'
import { RecallBrand } from '../pages/LandingPage'
import { Companion } from './Companion'
import { drawWalk } from './miraWalk'
import { Sky } from './Sky'

function ease(t) {
  const p = Math.min(1, Math.max(0, t))
  return p * p * (3 - 2 * p)
}

export function AuthStage({ children }) {
  const reduced = useReducedMotion()
  const [playing, setPlaying] = useState(() => !reduced)
  const [gesture, setGesture] = useState('present')
  const stage = useRef(null)
  const actor = useRef(null)
  const active = playing && !reduced

  useEffect(() => {
    if (!active) return
    const skip = e => { if (e.key === 'Escape') setPlaying(false) }
    window.addEventListener('keydown', skip)
    const root = stage.current
    const canvas = actor.current
    const pilot = canvas.parentElement
    const panel = root.querySelector('.access-panel')
    const image = new Image()
    let elapsed = 0, last, frame, cancelled = false
    function tick(now) {
      if (document.hidden || cancelled) return
      if (last != null) elapsed += Math.min(80, now - last) / 1000
      last = now
      const steps = Math.min(5, elapsed / .41)
      const reach = ease((elapsed - 1.98) / .46)
      const pull = ease((elapsed - 2.44) / .77)
      const release = ease((elapsed - 3.21) / .8)
      const mobile = window.matchMedia('(max-width: 780px)').matches
      const scale = mobile ? 1.65 : 1
      const unit = pilot.offsetWidth * scale / 560
      const originX = pilot.offsetLeft + pilot.offsetWidth / 2
      const originY = pilot.offsetTop + pilot.offsetHeight / 2
      const handleY = panel.offsetTop + panel.offsetHeight * (mobile ? .18 : .34)
      const travel = (mobile ? root.clientWidth * .56 : 0) + 90 * unit * (1 - pull)
      const x = panel.offsetLeft + travel - originX - (148 + (5-steps)*113)*unit
      const y = handleY - originY + 105*unit
      const style = root.style
      style.setProperty('--pilot-x', x * (1-release) + 'px')
      style.setProperty('--pilot-y', y * (1-release) + 'px')
      style.setProperty('--pilot-scale', 1 + (scale-1)*(1-release))
      style.setProperty('--panel-x', travel * (1-release) + 'px')
      style.setProperty('--open', ease((elapsed - 2.43) / .88))
      style.setProperty('--grip', reach*(1-release))
      style.setProperty('--arrive', ease(elapsed / .22))
      style.setProperty('--release', release)
      drawWalk(canvas, image, steps, reach, pull)
      if (elapsed < 4.01) frame = requestAnimationFrame(tick)
      else setPlaying(false)
    }
    function resume() {
      cancelAnimationFrame(frame)
      last = null
      if (!document.hidden && !cancelled) frame = requestAnimationFrame(tick)
    }
    image.onload = () => {
      if (cancelled) return
      document.addEventListener('visibilitychange', resume)
      resume()
    }
    image.onerror = () => { if (!cancelled) setPlaying(false) }
    image.src = '/mira-welcome.webp'
    return () => {
      cancelled = true
      cancelAnimationFrame(frame)
      root.removeAttribute('style')
      document.removeEventListener('visibilitychange', resume)
      window.removeEventListener('keydown', skip)
    }
  }, [active])

  return (
    <main className="auth-cinema" data-theme="dark">
      <Sky />
      <header className="cinema-bar">
        <RecallBrand to="/welcome" />
        <Link className="back-home" to="/welcome"><ArrowLeft size={17} /> Back to home</Link>
        {!reduced && (
          <button type="button" onClick={() => {
            setGesture('present')
            setPlaying(!active)
          }}>
            {active ? <SkipForward size={15} /> : <RotateCcw size={15} />}
            {active ? 'Skip intro' : 'Replay intro'}
          </button>
        )}
      </header>
      <div ref={stage} className={active ? 'docking playing' : 'docking'}>
        <div className="pilot">
          <Companion gesture={gesture} />
          {active && <canvas aria-hidden="true" ref={actor} width="560" height="560" />}
        </div>
        <section className="access-panel"
          onFocusCapture={event => {
            setPlaying(false)
            if (event.target.matches('input[autocomplete$="password"]')) setGesture('away')
          }}
          onBlurCapture={event => {
            if (event.target.matches('input[autocomplete$="password"]')) setGesture('return')
          }}>
          <div className="auth-form-wrap">{children}</div>
        </section>
      </div>
    </main>
  )
}
