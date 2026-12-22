import { useEffect, useRef } from 'react'

const GOOGLE_CLIENT_ID = String(import.meta.env.VITE_GOOGLE_CLIENT_ID || '').trim()

export function GoogleSignInButton({ onCredential, onError, disabled = false }) {
  const containerRef = useRef(null)

  useEffect(() => {
    if (!GOOGLE_CLIENT_ID || !containerRef.current) return undefined

    let cancelled = false

    const renderBtn = () => {
      if (cancelled || !containerRef.current || !window.google?.accounts?.id) return
      containerRef.current.innerHTML = ''
      window.google.accounts.id.initialize({
        client_id: GOOGLE_CLIENT_ID,
        callback: (response) => {
          if (response?.credential) {
            onCredential?.(response.credential)
          } else {
            onError?.('Google did not return a sign-in credential.')
          }
        },
      })
      window.google.accounts.id.renderButton(containerRef.current, {
        theme: 'outline',
        size: 'large',
        shape: 'pill',
        text: 'continue_with',
        width: 340,
      })
    }

    if (window.google?.accounts?.id) {
      renderBtn()
      return () => {
        cancelled = true
      }
    }

    let script = document.querySelector('script[src="https://accounts.google.com/gsi/client"]')
    if (!script) {
      script = document.createElement('script')
      script.src = 'https://accounts.google.com/gsi/client'
      script.async = true
      script.defer = true
      document.head.appendChild(script)
    }
    script.addEventListener('load', renderBtn)
    return () => {
      cancelled = true
      script.removeEventListener('load', renderBtn)
    }
  }, [onCredential, onError])

  if (!GOOGLE_CLIENT_ID) return null

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-3 text-xs text-[var(--text-muted)]">
        <span className="h-px flex-1 bg-[var(--border)]" />
        <span>or</span>
        <span className="h-px flex-1 bg-[var(--border)]" />
      </div>
      <div
        ref={containerRef}
        className={`flex justify-center ${disabled ? 'pointer-events-none opacity-60' : ''}`}
      />
    </div>
  )
}
