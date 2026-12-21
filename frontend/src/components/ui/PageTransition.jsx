import { motion, useReducedMotion } from 'framer-motion'
import { easeOutCalm } from '../../motion/variants'

export function PageTransition({ children, className = '' }) {
  const prefersReduced = useReducedMotion()

  return (
    <motion.div
      initial={prefersReduced ? { opacity: 0 } : { opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      exit={prefersReduced ? { opacity: 0 } : { opacity: 0, y: -8 }}
      transition={{ duration: prefersReduced ? 0.12 : 0.28, ease: easeOutCalm }}
      className={className}
    >
      {children}
    </motion.div>
  )
}
