import { useEffect, useRef } from 'react'
import { Layers } from 'lucide-react'

export function Companion({ compact = false, pose, story, onSceneStatus }) {
  const ref = useRef(null)
  useEffect(() => {
    const canvas = ref.current
    let active = true
    let dispose
    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting || !active) return
      observer.disconnect()
      import('./companionScene').then(async ({ mountCompanion }) => {
        if (!active) return
        dispose = await mountCompanion(canvas, { compact, pose, story }, () => active)
        if (!active) dispose?.()
        else onSceneStatus?.(dispose ? 'ready' : 'failed')
      }).catch(error => {
        if (!active) return
        onSceneStatus?.('failed')
        console.warn('Using Recall icon fallback', error)
      })
    })
    observer.observe(pose ? canvas.closest('.docking') : canvas)
    return () => {
      active = false
      observer.disconnect()
      dispose?.()
    }
  }, [compact, pose, story, onSceneStatus])

  return (
    <div className={compact ? 'companion mini' : 'companion'} aria-hidden="true">
      <div className="illuminated-ring" />
      <canvas ref={ref} width="600" height="600" />
      <Layers className="assistant-mark" />
    </div>
  )
}
