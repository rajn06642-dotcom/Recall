import { motion, useReducedMotion } from 'framer-motion'

export function TypingIndicator() {
  const prefersReduced = useReducedMotion()

  return (
    <div
      className="inline-flex items-center gap-1.5 px-4 py-3 rounded-2xl rounded-tl-sm border border-[var(--accent-violet)]/25 bg-[var(--accent-violet-soft)]"
      role="status"
      aria-label="AI tutor is typing"
    >
      {[0, 1, 2].map((i) => (
        <motion.span
          key={i}
          className="h-2 w-2 rounded-full bg-[var(--accent-violet)]"
          animate={prefersReduced ? { opacity: 0.7 } : { y: [0, -5, 0], opacity: [0.45, 1, 0.45] }}
          transition={
            prefersReduced
              ? { duration: 0 }
              : {
                  duration: 0.9,
                  repeat: Infinity,
                  delay: i * 0.16,
                  ease: 'easeInOut',
                }
          }
        />
      ))}
    </div>
  )
}
