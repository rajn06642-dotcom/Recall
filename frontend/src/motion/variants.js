export const easeOutCalm = [0.22, 1, 0.36, 1]

export const springSoft = {
  type: 'spring',
  stiffness: 220,
  damping: 26,
  mass: 0.9,
}

export const springSnappy = {
  type: 'spring',
  stiffness: 420,
  damping: 32,
  mass: 0.7,
}

export const fadeUp = {
  hidden: { opacity: 0, y: 12 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.3, ease: easeOutCalm },
  },
  exit: {
    opacity: 0,
    y: -8,
    transition: { duration: 0.2, ease: easeOutCalm },
  },
}

export const stagger = {
  hidden: { opacity: 1 },
  visible: {
    opacity: 1,
    transition: {
      staggerChildren: 0.06,
      delayChildren: 0.04,
    },
  },
}

export const scaleIn = {
  hidden: { opacity: 0, scale: 0.96 },
  visible: {
    opacity: 1,
    scale: 1,
    transition: { duration: 0.24, ease: easeOutCalm },
  },
  exit: {
    opacity: 0,
    scale: 0.96,
    transition: { duration: 0.16, ease: easeOutCalm },
  },
}

export const slideDirection = {
  enter: (direction = 1) => ({
    opacity: 0,
    x: direction >= 0 ? 36 : -36,
  }),
  center: {
    opacity: 1,
    x: 0,
    transition: { duration: 0.28, ease: easeOutCalm },
  },
  exit: (direction = 1) => ({
    opacity: 0,
    x: direction >= 0 ? -36 : 36,
    transition: { duration: 0.22, ease: easeOutCalm },
  }),
}
