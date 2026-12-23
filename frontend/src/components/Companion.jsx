import { useEffect, useRef } from 'react'
import { useReducedMotion } from 'framer-motion'

// The supplied welcome clip has three gestures: present, look away, return.
const gestures = {
  present: [0, 1.2],
  away: [1.45, 2.65],
  return: [2.85, 3.75],
}

export function Companion({ compact = false, gesture }) {
  const player = useRef(null)
  const reduced = useReducedMotion()
  const source = gesture ? '/mira-welcome' : '/mira-wave'

  useEffect(() => {
    const video = player.current
    if (!video) return
    const [start, end] = gestures[gesture] || [0, Infinity]
    function stop() {
      if (video.currentTime >= end) video.pause()
    }
    video.addEventListener('timeupdate', stop)
    video.currentTime = start
    video.play().catch(() => {
      // The poster remains available when autoplay is disabled.
    })
    return () => {
      video.removeEventListener('timeupdate', stop)
      video.pause()
    }
  }, [gesture, reduced])

  return (
    <div className={compact ? 'companion mini' : 'companion'} aria-hidden="true">
      {reduced ? <img className="mira" src={source + '.webp'} alt="" /> : (
        <video className="mira" ref={player} muted playsInline disablePictureInPicture
          poster={source + '.webp'} src={source + '.mp4'} />
      )}
    </div>
  )
}
