import { useEffect, useRef } from 'react'

export function Companion({ compact = false, pose, story }) {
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
      }).catch(error => {
        if (active) console.warn('Using portrait fallback', error)
      })
    })
    observer.observe(pose ? canvas.closest('.docking') : canvas)
    return () => {
      active = false
      observer.disconnect()
      dispose?.()
    }
  }, [compact, pose, story])

  return (
    <div className={compact ? 'companion mini' : 'companion'} aria-hidden="true">
      <div className="illuminated-ring" />
      <canvas ref={ref} width="600" height="600" />
      <img className="portrait" src="/priya.jpg" alt="" />
    </div>
  )
}
