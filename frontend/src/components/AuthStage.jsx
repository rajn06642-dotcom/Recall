import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, RotateCcw, SkipForward } from 'lucide-react'
import { useReducedMotion } from 'framer-motion'
import { RecallBrand } from '../pages/LandingPage'
import { Companion } from './Companion'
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
  const active = playing && !reduced

  useEffect(() => {
    if (!active) return
    const skip = e => { if (e.key === 'Escape') skipIntro() }
    window.addEventListener('keydown', skip)
    const root = stage.current
    return () => {
      root?.removeAttribute('style')
      window.removeEventListener('keydown', skip)
    }
  }, [active])

  function skipIntro() {
    stage.current?.removeAttribute('style')
    setPlaying(false)
  }

  function step({ elapsed, reach, pull, release, hand }) {
    const root = stage.current
    if (!root || elapsed >= 4.15) return skipIntro()
    const pilot = root.querySelector('.pilot')
    const panel = root.querySelector('.access-panel')
    const mobile = window.matchMedia('(max-width: 780px)').matches
    const scale = mobile ? 1.72 : 1
    const size = pilot.offsetWidth * scale
    const handleY = panel.offsetTop + panel.offsetHeight * (mobile ? .18 : .34)
    // Project the knuckles into the same coordinate system as the panel handle.
    const travel = (mobile ? root.clientWidth * .57 : 0) + size * .18 * (1 - pull)
    const approach = Math.max(0, 1 - elapsed / 1.95)
    const dx = .29 + (hand.x / 2 - .29) * reach
    const dy = .175 + (hand.y / 2 - .175) * reach
    const x = panel.offsetLeft + travel - pilot.offsetLeft - pilot.offsetWidth / 2 - size * (dx + .94 * approach)
    const y = handleY - pilot.offsetTop - pilot.offsetHeight / 2 + size * dy
    const style = root.style
    style.setProperty('--pilot-x', x * (1-release) + 'px')
    style.setProperty('--pilot-y', y * (1-release) + 'px')
    style.setProperty('--pilot-scale', 1 + (scale-1)*(1-release))
    style.setProperty('--panel-x', travel * (1-release) + 'px')
    style.setProperty('--open', ease((elapsed - 2.43) / .88))
    style.setProperty('--grip', reach*(1-release))
    style.setProperty('--arrive', ease(elapsed / .22))
    style.setProperty('--release', release)
  }

  return (
    <main className="auth-cinema" data-theme="dark">
      <Sky />
      <header className="cinema-bar">
        <RecallBrand to="/welcome" />
        <Link className="back-home" to="/welcome"><ArrowLeft size={17} /> Back to home</Link>
        {!reduced && (
          <button type="button" onClick={() => {
            setGesture('present')
            if (active) skipIntro()
            else setPlaying(true)
          }}>
            {active ? <SkipForward size={15} /> : <RotateCcw size={15} />}
            {active ? 'Skip intro' : 'Replay intro'}
          </button>
        )}
      </header>
      <div ref={stage} className={active ? 'docking playing' : 'docking'}>
        <div className="pilot">
          <Companion gesture={gesture} onStep={active ? step : null} onSkip={skipIntro} />
        </div>
        <section className="access-panel"
          onPointerDown={active ? skipIntro : undefined}
          onFocusCapture={event => {
            skipIntro()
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
