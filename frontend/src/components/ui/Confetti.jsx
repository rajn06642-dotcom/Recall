import { useMemo } from 'react'
import { motion, useReducedMotion } from 'framer-motion'

const COLORS = ['#22d3ee', '#a78bfa', '#34d399', '#fbbf24', '#fb7185', '#38bdf8']

export function Confetti({ active = false }) {
  const prefersReduced = useReducedMotion()

  const particles = useMemo(() => {
    return Array.from({ length: 34 }).map((_, i) => {
      const angle = (i / 34) * Math.PI * 2 + (i % 3) * 0.14
      const distance = 90 + (i % 5) * 42
      return {
        id: i,
        x: Math.cos(angle) * distance,
        y: Math.sin(angle) * distance - 40,
        rotate: (i % 2 === 0 ? 1 : -1) * (180 + (i % 4) * 90),
        color: COLORS[i % COLORS.length],
        size: 6 + (i % 4) * 2,
        delay: (i % 6) * 0.03,
        shape: i % 3 === 0 ? 'rounded-full' : 'rounded-xs',
      }
    })
  }, [])

  if (!active || prefersReduced) return null

  return (
    <div
      className="pointer-events-none absolute inset-0 flex items-center justify-center overflow-hidden z-20"
      aria-hidden="true"
    >
      {particles.map((p) => (
        <motion.span
          key={p.id}
          initial={{ opacity: 1, x: 0, y: 0, scale: 0.4, rotate: 0 }}
          animate={{ opacity: [1, 1, 0], x: p.x, y: p.y + 110, scale: [0.4, 1.1, 0.8], rotate: p.rotate }}
          transition={{ duration: 1.45, delay: p.delay, ease: [0.2, 0.7, 0.3, 1] }}
          className={`absolute ${p.shape}`}
          style={{
            width: p.size,
            height: p.shape === 'rounded-full' ? p.size : p.size * 0.6,
            backgroundColor: p.color,
          }}
        />
      ))}
    </div>
  )
}
