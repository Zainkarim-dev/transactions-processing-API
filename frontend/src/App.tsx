import { useEffect, useState } from 'react'
import { LoaderCircle } from 'lucide-react'
import { AuthScreen } from './components/AuthScreen'
import { FinanceDashboard } from './components/FinanceDashboard'
import { getCurrentUser, getStoredToken, setAccessToken } from './lib/api'
import type { User } from './types'

function App() {
  const [user, setUser] = useState<User | null>(null)
  const [checkingSession, setCheckingSession] = useState(() => Boolean(getStoredToken()))

  useEffect(() => {
    let active = true
    const token = getStoredToken()

    if (!token) {
      return () => {
        active = false
      }
    }

    setAccessToken(token)
    void getCurrentUser()
      .then((currentUser) => {
        if (active) setUser(currentUser)
      })
      .catch(() => {
        if (active) setAccessToken(null)
      })
      .finally(() => {
        if (active) setCheckingSession(false)
      })

    return () => {
      active = false
    }
  }, [])

  function signOut() {
    setAccessToken(null)
    setUser(null)
  }

  if (checkingSession) {
    return (
      <main className="session-loading">
        <LoaderCircle className="spin" size={24} />
        <span>Opening your ledger…</span>
      </main>
    )
  }

  return user ? (
    <FinanceDashboard user={user} onSignOut={signOut} />
  ) : (
    <AuthScreen onAuthenticated={setUser} />
  )
}

export default App
