import { useState, type FormEvent } from 'react'
import {
  ArrowRight,
  ArrowUpRight,
  CircleDollarSign,
  Fingerprint,
  ShieldCheck,
} from 'lucide-react'
import './AuthScreen.css'
import { apiRequest, getCurrentUser, setAccessToken } from '../lib/api'
import type { AccessToken, User } from '../types'

interface AuthScreenProps {
  onAuthenticated: (user: User) => void
}

export function AuthScreen({ onAuthenticated }: AuthScreenProps) {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setBusy(true)

    const formData = new FormData(event.currentTarget)
    const email = String(formData.get('email') ?? '')
    const password = String(formData.get('password') ?? '')

    try {
      let token: AccessToken
      if (mode === 'register') {
        token = await apiRequest<AccessToken>('/api/auth/register', {
          method: 'POST',
          body: JSON.stringify({
            name: String(formData.get('name') ?? ''),
            email,
            password,
          }),
        })
      } else {
        const credentials = new URLSearchParams({ username: email, password })
        token = await apiRequest<AccessToken>('/api/auth/token', {
          method: 'POST',
          headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
          body: credentials,
        })
      }

      setAccessToken(token.access_token)
      const user = await getCurrentUser()
      onAuthenticated(user)
    } catch (requestError) {
      setAccessToken(null)
      setError(
        requestError instanceof Error
          ? requestError.message
          : 'We could not sign you in. Please try again.',
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-story">
        <div className="brand brand-light">
          <span className="brand-mark"><CircleDollarSign size={22} /></span>
          <span>pocket ledger</span>
        </div>
        <div className="story-copy">
          <span className="eyebrow eyebrow-light">A clearer view of your money</span>
          <h1>Good money habits start with a little clarity.</h1>
          <p>
            Bring your everyday accounts, activity, and transfers together in
            one calm place.
          </p>
        </div>
        <div className="story-preview" aria-label="Personal finance dashboard preview">
          <div className="preview-top">
            <span className="preview-icon"><Fingerprint size={19} /></span>
            <span className="preview-label">YOUR MONEY, ORGANIZED</span>
            <ArrowUpRight size={17} />
          </div>
          <strong>Start with a clean slate</strong>
          <span className="preview-caption">Your own accounts and activity, together.</span>
          <div className="preview-line" aria-hidden="true">
            <span /><span /><span /><span /><span /><span /><span /><span />
          </div>
        </div>
        <div className="auth-footnote">
          <ShieldCheck size={16} />
          <span>Local sandbox. No real money is moved.</span>
        </div>
      </section>

      <section className="auth-panel">
        <div className="auth-panel-top">
          <span className="eyebrow">PERSONAL FINANCE SANDBOX</span>
          <span className="secure-label"><ShieldCheck size={15} /> Secure sign in</span>
        </div>
        <div className="auth-form-wrap">
          <div className="auth-heading">
            <h2>{mode === 'login' ? 'Welcome back' : 'Create your account'}</h2>
            <p>
              {mode === 'login'
                ? 'Sign in to pick up where you left off.'
                : 'Start exploring your money dashboard.'}
            </p>
          </div>

          <div className="auth-tabs" role="tablist" aria-label="Account access">
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'login'}
              className={mode === 'login' ? 'active' : ''}
              onClick={() => {
                setMode('login')
                setError('')
              }}
            >
              Sign in
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'register'}
              className={mode === 'register' ? 'active' : ''}
              onClick={() => {
                setMode('register')
                setError('')
              }}
            >
              Create account
            </button>
          </div>

          <form className="auth-form" onSubmit={submit}>
            {mode === 'register' && (
              <label>
                Your name
                <input name="name" autoComplete="name" required maxLength={100} />
              </label>
            )}
            <label>
              Email address
              <input
                name="email"
                type="email"
                autoComplete="email"
                placeholder="you@example.com"
                required
              />
            </label>
            <label>
              Password
              <input
                name="password"
                type="password"
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                minLength={8}
                maxLength={100}
                required
              />
            </label>

            {error && <p className="form-error" role="alert">{error}</p>}

            <button className="button button-primary auth-submit" type="submit" disabled={busy}>
              {busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}
              {!busy && <ArrowRight size={17} />}
            </button>
          </form>

          <p className="auth-privacy">
            <ShieldCheck size={15} />
            Your account is for this local demo environment.
          </p>
        </div>
        <div className="auth-panel-footer">
          <span>Built for everyday financial clarity</span>
          <span>Personal finance · Demo</span>
        </div>
      </section>
    </main>
  )
}
