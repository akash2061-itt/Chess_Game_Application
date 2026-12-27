import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { ROUTES } from '../app/routes'
import ChessBoard from '../components/ChessBoard'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import { authApi } from '../services/api'

const AUTH_MODE_LOGIN = 'login'
const AUTH_MODE_REGISTER = 'register'
const AUTH_MODE_FORGOT = 'forgot'
const AUTH_MODE_RESET = 'reset'
const SHOWCASE_FEN = 'r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4'

export default function AuthPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const resetUid = searchParams.get('uid') || ''
  const resetToken = searchParams.get('token') || ''
  const hasResetLinkParams = Boolean(resetUid && resetToken)

  const [authMode, setAuthMode] = useState(
    hasResetLinkParams ? AUTH_MODE_RESET : AUTH_MODE_LOGIN
  )
  const [username, setUsername] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  const { login, register, continueAsGuest } = useAuth()
  const { boardTheme } = useTheme()
  const navigate = useNavigate()

  useEffect(() => {
    if (hasResetLinkParams) {
      setAuthMode(AUTH_MODE_RESET)
    }
  }, [hasResetLinkParams])

  const isLoginMode = authMode === AUTH_MODE_LOGIN
  const isRegisterMode = authMode === AUTH_MODE_REGISTER
  const isForgotMode = authMode === AUTH_MODE_FORGOT
  const isResetMode = authMode === AUTH_MODE_RESET

  const switchMode = (nextMode) => {
    setAuthMode(nextMode)
    setErrorMessage('')
    setSuccessMessage('')
    if (hasResetLinkParams && nextMode !== AUTH_MODE_RESET) {
      setSearchParams({}, { replace: true })
    }
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setErrorMessage('')
    setSuccessMessage('')
    setIsSubmitting(true)
    try {
      if (isLoginMode) {
        await login(email, password)
        navigate(ROUTES.HOME)
      } else if (isRegisterMode) {
        await register(username, email, password)
        setSuccessMessage('Account created with a provisional 1200 Elo rating. You can now log in.')
        setAuthMode(AUTH_MODE_LOGIN)
        setPassword('')
      } else if (isForgotMode) {
        const result = await authApi.requestPasswordReset({ email })
        setSuccessMessage(result.message)
      } else if (isResetMode) {
        if (password !== confirmPassword) {
          setErrorMessage('Passwords do not match.')
          return
        }
        const result = await authApi.confirmPasswordReset({
          uid: resetUid,
          token: resetToken,
          new_password: password,
        })
        setSearchParams({}, { replace: true })
        setAuthMode(AUTH_MODE_LOGIN)
        setPassword('')
        setConfirmPassword('')
        setSuccessMessage(result.message)
      }
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setIsSubmitting(false)
    }
  }

  const handleContinueAsGuest = () => {
    continueAsGuest()
    navigate(ROUTES.HOME)
  }

  const headingText = isRegisterMode
    ? 'Create your account'
    : isForgotMode
      ? 'Reset your password'
      : isResetMode
        ? 'Choose a new password'
        : 'Welcome back'

  const subtitleText = isRegisterMode
    ? 'New accounts start at 1200 provisional Elo.'
    : isForgotMode
      ? 'Enter your account email to receive a password reset link.'
      : isResetMode
        ? 'Enter a new password with at least 8 characters.'
        : 'Sign in to play rated games, join tournaments, and track your Elo.'

  const submitLabel = isSubmitting
    ? 'Please wait...'
    : isRegisterMode
      ? 'Create Account'
      : isForgotMode
        ? 'Send Reset Link'
        : isResetMode
          ? 'Reset Password'
          : 'Log In'

  return (
    <div className="auth-stage">
      <section className="auth-showcase">
        <div className="auth-showcase-brand">
          <img src="/knight-logo.jpg" alt="Chess Arena" className="auth-showcase-logo" />
          <h1>Chess Arena</h1>
        </div>
        <p className="muted" style={{ margin: 0, fontSize: '1.08rem' }}>
          Play real-time rated games, learn from engine coaching, solve daily tactics, and compete in live tournaments.
        </p>
        <div className="auth-board-wrap">
          <ChessBoard
            fen={SHOWCASE_FEN}
            legalMoves={[]}
            lastMoveUci="d1h5"
            interactive={false}
            boardTheme={boardTheme}
            onMoveAttempt={() => {}}
          />
        </div>
        <div className="auth-feature-row">
          <span className="auth-feature-pill">♟ Rated Live Play</span>
          <span className="auth-feature-pill">🧩 Daily Puzzles & Rush</span>
          <span className="auth-feature-pill">🏆 Live Tournaments</span>
          <span className="auth-feature-pill">🤖 Coach & Game Review</span>
        </div>
      </section>

      <section className="auth-card">
        <div className="auth-tabs">
          <button
            type="button"
            className={`auth-tab ${isLoginMode ? 'auth-tab-active' : ''}`}
            onClick={() => switchMode(AUTH_MODE_LOGIN)}
          >
            Log In
          </button>
          <button
            type="button"
            className={`auth-tab ${isRegisterMode ? 'auth-tab-active' : ''}`}
            onClick={() => switchMode(AUTH_MODE_REGISTER)}
          >
            Sign Up
          </button>
        </div>

        <h2 style={{ margin: '0 0 0.25rem' }}>{headingText}</h2>
        <p className="muted" style={{ marginTop: 0, fontSize: '0.92rem' }}>
          {subtitleText}
        </p>

        {errorMessage && <div className="alert-error">{errorMessage}</div>}
        {successMessage && <div className="alert-success">{successMessage}</div>}

        <form onSubmit={handleSubmit}>
          {isRegisterMode && (
            <div className="form-group">
              <label htmlFor="auth-username">Username</label>
              <input
                id="auth-username"
                type="text"
                required
                minLength={3}
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                placeholder="chess_player"
              />
            </div>
          )}

          {!isResetMode && (
            <div className="form-group">
              <label htmlFor="auth-email">Email</label>
              <input
                id="auth-email"
                type="email"
                required
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="player@example.com"
              />
            </div>
          )}

          {!isForgotMode && (
            <div className="form-group">
              <label htmlFor="auth-password">
                {isResetMode ? 'New Password' : 'Password'}
              </label>
              <input
                id="auth-password"
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                placeholder="At least 8 characters"
              />
            </div>
          )}

          {isResetMode && (
            <div className="form-group">
              <label htmlFor="auth-confirm-password">Confirm New Password</label>
              <input
                id="auth-confirm-password"
                type="password"
                required
                minLength={8}
                value={confirmPassword}
                onChange={(event) => setConfirmPassword(event.target.value)}
                placeholder="Re-enter your new password"
              />
            </div>
          )}

          <button type="submit" className="btn" style={{ width: '100%' }} disabled={isSubmitting}>
            {submitLabel}
          </button>
        </form>

        {isLoginMode && (
          <div style={{ marginTop: '0.8rem', textAlign: 'right' }}>
            <button
              type="button"
              className="auth-link-btn"
              onClick={() => switchMode(AUTH_MODE_FORGOT)}
            >
              Forgot password?
            </button>
          </div>
        )}

        {(isForgotMode || isResetMode) && (
          <div style={{ marginTop: '0.8rem', textAlign: 'center' }}>
            <button
              type="button"
              className="auth-link-btn"
              onClick={() => switchMode(AUTH_MODE_LOGIN)}
            >
              Back to Log In
            </button>
          </div>
        )}

        <div className="auth-divider">or</div>

        <button
          type="button"
          className="btn btn-secondary"
          style={{ width: '100%' }}
          onClick={handleContinueAsGuest}
        >
          Continue as Guest
        </button>
        <p className="muted" style={{ fontSize: '0.8rem', marginBottom: 0, textAlign: 'center' }}>
          Play local 2P, Beginner/Intermediate AI, and daily puzzles without an account.
        </p>
      </section>
    </div>
  )
}
