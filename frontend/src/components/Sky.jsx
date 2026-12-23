import { useEffect, useRef } from 'react'

// Star positions use a fixed seed so the sky stays in place between routes.
export function Sky({ ambient = false }) {
  const canvas = useRef(null)
  useEffect(() => {
    const layer = canvas.current
    const ctx = layer.getContext('2d')
    if (!ctx) return
    const reduced = matchMedia('(prefers-reduced-motion: reduce)')
    let seed = 73
    const random = () => {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0
      return seed / 4294967296
    }
    const stars = Array.from({ length: ambient ? 340 : 880 }, () => ({
      u: random(), v: random(), z: .15 + random() * .85, phase: random() * Math.PI * 2,
    }))
    let width, height, frame, last = 0, visible = false, start
    function paint(now) {
      start ??= now
      const t = reduced.matches ? 10 : (now - start) / 1000
      const zoom = 1 - .38 * Math.max(0, 1 - t / 1.9) ** 3
      ctx.clearRect(0, 0, width, height)
      ctx.fillStyle = '#e2ecff'
      for (const { u, v, z, phase } of stars) {
        const depth = (1 - (1 - zoom) * z)
        const x = (((u + t * z * .0014) % 1 - .5) * depth + .5) * width
        const y = ((v - .5) * depth + .5) * height
        const r = .32 + z ** 5 * .85
        ctx.globalAlpha = z * (.55 + .27 * Math.sin(t * .85 + phase))
        ctx.fillRect(x, y, r, r)
        if (z > .988) {
          ctx.globalAlpha *= .68
          ctx.fillRect(x - 2, y, 5, .7)
          ctx.fillRect(x, y - 2, .7, 5)
        }
      }
    }
    function animate(now) {
      if (now - last > (ambient ? 90 : 40)) { paint(now); last = now }
      frame = requestAnimationFrame(animate)
    }
    function update() {
      cancelAnimationFrame(frame)
      if (!visible || document.hidden || !width) return
      paint(performance.now())
      if (!reduced.matches) frame = requestAnimationFrame(animate)
    }
    const resize = new ResizeObserver(() => {
      const dpr = Math.min(1.5, devicePixelRatio)
      width = layer.clientWidth
      height = layer.clientHeight
      layer.width = width * dpr
      layer.height = height * dpr
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      update()
    })
    const observer = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; update() })
    observer.observe(layer)
    resize.observe(layer)
    document.addEventListener('visibilitychange', update)
    reduced.addEventListener('change', update)
    return () => {
      cancelAnimationFrame(frame)
      observer.disconnect()
      resize.disconnect()
      document.removeEventListener('visibilitychange', update)
      reduced.removeEventListener('change', update)
    }
  }, [ambient])

  return (
    <div className="sky" aria-hidden="true">
      <canvas ref={canvas} />
      <div className="planet" />
      <i /><i />
    </div>
  )
}
