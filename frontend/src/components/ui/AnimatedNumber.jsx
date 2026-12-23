import { useEffect, useRef, useState } from 'react'
import { animate, useInView, useMotionValue, useReducedMotion } from 'framer-motion'
import { easeOutCalm } from '../../motion/variants'

export function AnimatedNumber({
  value = 0,
  duration = 0.85,
  decimals = 0,
  suffix = '',
  prefix = '',
  className = '',
}) {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, amount: 0.2 })
  const prefersReduced = useReducedMotion()
  const motionVal = useMotionValue(0)
  const [display, setDisplay] = useState(prefersReduced ? value : 0)

  useEffect(() => {
    if (prefersReduced) {
      return undefined
    }
    if (!isInView) return undefined
    const controls = animate(motionVal, value, {
      duration,
      ease: easeOutCalm,
      onUpdate: (latest) => setDisplay(latest),
    })
    return () => controls.stop()
  }, [value, duration, isInView, prefersReduced, motionVal])

  const formatted = Number(prefersReduced ? value : display).toFixed(decimals)

  return (
    <span ref={ref} className={`tabular-nums ${className}`}>
      {prefix}
      {formatted}
      {suffix}
    </span>
  )
}
