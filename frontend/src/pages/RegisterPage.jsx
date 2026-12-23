import { useCallback, useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { ArrowRight, Check, Eye, EyeOff } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { GoogleSignInButton } from '../components/ui/GoogleSignInButton'
import { RecallBrand } from './LandingPage'

export default function RegisterPage() {
  const { isAuthenticated, register, googleLogin } = useAuth()
  const { pushToast } = useToast()
  const navigate = useNavigate()

  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [consent, setConsent] = useState(true)
  const [submitError, setSubmitError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSubmitError('')
    if (!name.trim() || name.trim().length < 2) {
      setSubmitError('Please enter your name (at least 2 characters).')
      return
    }
    if (!email.trim() || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setSubmitError('Please enter a valid email address.')
      return
    }
    if (!password || password.length < 6) {
      setSubmitError('Password must be at least 6 characters.')
      return
    }
    if (!consent) {
      setSubmitError('Please accept data processing consent to create an account.')
      return
    }
    setSubmitting(true)
    try {
      await register({
        name: name.trim(),
        email: email.trim(),
        password,
        consent_accepted: consent,
      })
      pushToast({ title: 'Account created', description: 'Welcome to Recall.', variant: 'success' })
      navigate('/', { replace: true })
    } catch (err) {
      setSubmitError(err?.message || 'Unable to create account. Please try again.')
    } finally {
      setSubmitting(false)
    }
  }

  const handleGoogleCredential = useCallback(
    async (credential) => {
      setSubmitError('')
      setSubmitting(true)
      try {
        await googleLogin(credential)
        pushToast({ title: 'Welcome to Recall', description: 'Signed in with Google.', variant: 'success' })
        navigate('/', { replace: true })
      } catch (err) {
        setSubmitError(err?.message || 'Google sign-in failed. Please try again.')
      } finally {
        setSubmitting(false)
      }
    },
    [googleLogin, navigate, pushToast]
  )

  if (isAuthenticated) {
    return <Navigate to="/" replace />
  }

  return (
    <main className="auth-screen">
      <aside className="auth-aside">
        <RecallBrand to="/" />
        <div className="auth-aside-copy">
          <span className="eyebrow">
            <span className="live-dot" /> YOUR NOTES ARE WAITING
          </span>
          <h1>
            Make the next visit <em>count.</em>
          </h1>
          <p>One small review today is a gift to your future self.</p>
          <div className="auth-aside-mark">
            <span>01</span>
            <span>LEARN · REMEMBER · RETURN</span>
          </div>
        </div>
        <span className="auth-aside-footer">A STUDY COMPANION FOR THE LONG GAME</span>
      </aside>

      <section className="auth-main">
        <Link to="/" className="auth-back">
          ← Back to the welcome page
        </Link>

        <div className="auth-form-wrap">
          <span className="auth-overline">YOUR NEXT CHAPTER</span>
          <h2>Start your notebook.</h2>
          <p>Create an account to keep your topics and review history together.</p>

          <form className="account-form" onSubmit={handleSubmit} noValidate>
            <label className="field-label">
              Your name
              <input
                id="reg-name"
                type="text"
                autoComplete="name"
                required
                maxLength={70}
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="How should we greet you?"
              />
            </label>

            <label className="field-label">
              Email address
              <input
                id="reg-email"
                type="email"
                autoComplete="email"
                required
                maxLength={254}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
              />
            </label>

            <label className="field-label">
              Password
              <div className="password-wrap">
                <input
                  id="reg-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="new-password"
                  required
                  minLength={6}
                  maxLength={128}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="At least 6 characters"
                />
                <button
                  type="button"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  onClick={() => setShowPassword((prev) => !prev)}
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </label>

            <label className="flex items-start gap-2.5 text-xs text-[var(--text-muted)] cursor-pointer select-none mt-3">
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
                className="mt-0.5 accent-[var(--moss)]"
              />
              <span>
                I consent to storing my quiz attempts and study durations for retention estimates
                (export or delete anytime on{' '}
                <Link to="/privacy" className="text-[var(--moss)] underline">
                  Privacy &amp; Data
                </Link>
                ).
              </span>
            </label>

            {submitError ? (
              <div className="auth-error" role="alert">
                {submitError}
              </div>
            ) : null}

            <button type="submit" className="recall-primary auth-submit" disabled={submitting}>
              <span>{submitting ? 'One moment…' : 'Create account'}</span>
              <ArrowRight size={16} />
            </button>
          </form>

          <GoogleSignInButton
            onCredential={handleGoogleCredential}
            onError={setSubmitError}
            disabled={submitting}
          />

          <div className="auth-switch">
            Already have a notebook? <Link to="/login">Sign in</Link>
          </div>

          <div className="auth-privacy">
            <Check size={14} /> Your topics and quiz results stay in your account.
          </div>
        </div>

        <div className="auth-main-foot">
          Recall gives study guidance, not a guarantee of what you’ll remember.
        </div>
      </section>
    </main>
  )
}
