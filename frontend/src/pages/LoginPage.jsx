import { useStudyDestination } from '../hooks/useStudyDestination'
import { AuthStage } from '../components/AuthStage'
import { useCallback, useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { ArrowRight, Check, Eye, EyeOff } from 'lucide-react'
import { useAuth } from '../context/useAuth'
import { useToast } from '../context/useToast'
import { GoogleSignInButton } from '../components/ui/GoogleSignInButton'

export default function LoginPage() {
  const { isAuthenticated, login, googleLogin, continueAsDemo } = useAuth()
  const { pushToast } = useToast()
  const navigate = useNavigate()
  const destination = useStudyDestination()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [submitError, setSubmitError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSubmitError('')
    if (!email.trim() || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setSubmitError('Please enter a valid email address.')
      return
    }
    if (!password || password.length < 6) {
      setSubmitError('Password must be at least 6 characters.')
      return
    }
    setSubmitting(true)
    try {
      await login({ email: email.trim(), password })
      pushToast({ title: 'Welcome back', description: 'Signed in to Recall.', variant: 'success' })
      navigate(destination, { replace: true })
    } catch (err) {
      setSubmitError(err?.message || 'Unable to sign in. Please try again.')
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
        pushToast({ title: 'Welcome back', description: 'Signed in with Google.', variant: 'success' })
        navigate(destination, { replace: true })
      } catch (err) {
        setSubmitError(err?.message || 'Google sign-in failed. Please try again.')
      } finally {
        setSubmitting(false)
      }
    },
    [destination, googleLogin, navigate, pushToast]
  )

  if (isAuthenticated) {
    return <Navigate to={destination} replace />
  }

  return (
    <AuthStage>
      <span className="auth-overline">SIGN IN</span>
      <h2>Welcome back</h2>
      <p>Pick up where you left off.</p>

      <form className="account-form" onSubmit={handleSubmit} noValidate>
        <label className="field-label">
          Email address
          <input
            id="login-email"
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
              id="login-password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="current-password"
              required
              maxLength={128}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Your password"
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

        {submitError ? (
          <div className="auth-error" role="alert">
            {submitError}
          </div>
        ) : null}

        <button type="submit" className="recall-primary auth-submit" disabled={submitting}>
          <span>{submitting ? 'One moment…' : 'Sign in'}</span>
          <ArrowRight size={16} />
        </button>
      </form>

      {import.meta.env.VITE_USE_MOCKS === 'true' ? (
        <button type="button" className="recall-outline mt-4 w-full" onClick={continueAsDemo}>
          Explore the demo
        </button>
      ) : (
        <GoogleSignInButton
          onCredential={handleGoogleCredential}
          onError={setSubmitError}
          disabled={submitting}
        />
      )}

      <div className="auth-switch">
        New to Recall? <Link to="/register" state={{ destination }}>Create an account</Link>
      </div>

      <div className="auth-privacy">
        <Check size={14} /> Your topics and quiz results stay in your account.
      </div>
    </AuthStage>
  )
}
