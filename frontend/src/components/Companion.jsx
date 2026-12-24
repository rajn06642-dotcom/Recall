import { useEffect, useRef, useState } from 'react'
import { useReducedMotion } from 'framer-motion'

// Keep the GPU context alive across the short gap between public routes.
let parked
function createScene() {
  const canvas = document.createElement('canvas')
  canvas.className = 'mira'
  const controller = new AbortController()
  const { signal } = controller
  const options = {}
  const model = fetch('/companion/mira.vrm', { signal }).then(response => {
    if (!response.ok) throw new Error('Model unavailable')
    return response.arrayBuffer()
  })
  const ready = Promise.all([import('./miraScene'), model]).then(([module, bytes]) => {
    if (!signal.aborted) return module.mountMira(canvas, bytes, options, signal)
  })
  return { canvas, options, ready, controller }
}

export function Companion({ compact = false, gesture = 'wave', onStep, onSkip }) {
  const host = useRef(null)
  const scene = useRef(null)
  const reduced = useReducedMotion()
  const [ready, setReady] = useState(false)
  const [failed, setFailed] = useState(false)
  const animate = !reduced && !failed && !navigator.connection?.saveData
  const mood = onStep ? 'walk' : gesture === 'away' ? 'privacy' : gesture === 'return' ? 'present' : gesture
  const poster = mood === 'privacy' ? 'away' : mood === 'present' ? 'present' : compact ? 'mira' : 'hello'

  useEffect(() => {
    if (!animate) return
    const current = !compact && parked ? parked : createScene()
    if (current === parked) {
      clearTimeout(current.expiry)
      parked = null
    }
    scene.current = current
    const { canvas, options, ready, controller } = current
    options.compact = compact
    host.current.appendChild(canvas)
    let detached = false
    const fallback = () => {
      if (detached) return
      controller.abort()
      setFailed(true)
    }
    const timeout = setTimeout(fallback, 12000)
    canvas.addEventListener('webglcontextlost', fallback)
    ready.then(() => {
      clearTimeout(timeout)
      if (!detached && !controller.signal.aborted) setReady(true)
    }).catch(fallback)

    return () => {
      detached = true
      clearTimeout(timeout)
      canvas.removeEventListener('webglcontextlost', fallback)
      canvas.remove()
      options.onStep = null
      options.key = null
      scene.current = null
      if (compact || parked || controller.signal.aborted) controller.abort()
      else {
        parked = current
        current.expiry = setTimeout(() => {
          parked = null
          controller.abort()
        }, 1500)
      }
      setReady(false)
    }
  }, [animate, compact])

  useEffect(() => {
    if (scene.current) {
      const { options } = scene.current
      const changed = options.key !== mood
      Object.assign(options, { mood, key: mood, onStep })
      if (changed) options.restart?.()
    }
    if (onStep && !animate) onSkip()
  }, [mood, onStep, onSkip, animate])

  return (
    <div className={compact ? 'companion mini' : 'companion'} aria-hidden="true">
      {(!ready || !animate) && <img className="mira" fetchpriority="high" src={'/companion/' + poster + '.webp'} alt="" />}
      {animate && <div ref={host} className="mira-renderer" style={{ opacity: ready ? 1 : 0 }} />}
    </div>
  )
}
