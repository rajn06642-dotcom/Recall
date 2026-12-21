import { motion, useReducedMotion } from 'framer-motion'
import { Award, Sparkles } from 'lucide-react'
import { getLevelMeta } from '../../config/levels'
import { springSnappy } from '../../motion/variants'
import { Button } from './Button'
import { Confetti } from './Confetti'
import { Modal } from './Modal'

export function LevelUpModal({ unlockedLevel, onClose, onStartNext }) {
  const prefersReduced = useReducedMotion()
  const meta = unlockedLevel ? getLevelMeta(unlockedLevel) : null

  return (
    <Modal
      open={Boolean(unlockedLevel)}
      onClose={onClose}
      title={meta ? `${meta.label} Level Unlocked` : 'Level Unlocked'}
      description="You met the unlock rule threshold on your latest quiz attempt."
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Stay here
          </Button>
          {meta ? (
            <Button onClick={() => onStartNext?.(meta.id)}>
              <Sparkles className="h-4 w-4" aria-hidden="true" />
              Try {meta.label}
            </Button>
          ) : null}
        </>
      }
    >
      {meta ? (
        <div className="relative flex flex-col items-center py-6 overflow-hidden">
          <Confetti active={Boolean(unlockedLevel)} />
          <motion.div
            initial={prefersReduced ? { scale: 1 } : { scale: 0.4, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={prefersReduced ? { duration: 0 } : springSnappy}
            className="relative z-10 flex h-20 w-20 items-center justify-center rounded-3xl border shadow-lg"
            style={{
              backgroundColor: meta.softVar,
              borderColor: meta.borderVar,
              color: meta.colorVar,
              boxShadow: prefersReduced ? undefined : `0 0 36px ${meta.softVar}`,
            }}
          >
            <Award className="h-10 w-10" aria-hidden="true" />
          </motion.div>
          <p className="relative z-10 mt-4 text-sm font-medium text-[var(--text)]">
            {meta.intent}
          </p>
          <p className="relative z-10 mt-1 text-xs text-[var(--text-muted)] text-center max-w-xs">
            {meta.summary}
          </p>
        </div>
      ) : null}
    </Modal>
  )
}
