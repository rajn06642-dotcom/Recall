import { useEffect, useRef, useState } from 'react'
import { useReducedMotion } from 'framer-motion'

export function Companion({ compact = false, gesture = 'wave', onStep, onSkip }) {
  const canvas = useRef(null)
  const options = useRef({ compact })
  const reduced = useReducedMotion()
  const [ready, setReady] = useState(false)
  const [failed, setFailed] = useState(false)
  const animate = !reduced && !failed && !navigator.connection?.saveData
  const mood = onStep ? 'walk' : gesture === 'away' ? 'privacy' : gesture === 'return' ? 'present' : gesture
  const poster = mood === 'privacy' ? 'away' : mood === 'present' ? 'present' : compact ? 'mira' : 'hello'

  useEffect(() => {
    Object.assign(options.current, { mood, key: mood, onStep })
    if (onStep && !animate) onSkip()
  }, [mood, onStep, onSkip, animate])

  useEffect(() => {
    if (!animate) return
    const controller = new AbortController()
    const { signal } = controller
    const node = canvas.current
    const fallback = () => { if (!signal.aborted) setFailed(true) }
    const timeout = setTimeout(fallback, 12000)
    node.addEventListener('webglcontextlost', fallback)
    options.current.onReady = () => {
      clearTimeout(timeout)
      if (!signal.aborted) setReady(true)
    }
    import('./miraScene').then(({ mountMira }) => {
      if (!signal.aborted) return mountMira(node, '/companion/mira.vrm', options.current, signal)
    }).catch(fallback)
    return () => {
      controller.abort()
      clearTimeout(timeout)
      node.removeEventListener('webglcontextlost', fallback)
      setReady(false)
    }
  }, [animate])

  return (
    <div className={compact ? 'companion mini' : 'companion'} aria-hidden="true">
      {(!ready || !animate) && <img className="mira" src={'/companion/' + poster + '.webp'} alt="" />}
      {animate && <canvas ref={canvas} className="mira" style={{ opacity: ready ? 1 : 0 }} />}
    </div>
  )
}
