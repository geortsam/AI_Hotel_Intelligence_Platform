import { AlertCircle, CheckCircle2, Hotel } from 'lucide-react'
import { useEffect, useId, useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { ROUTES } from '@/router/routes'
import { ApiError } from '@/services/api/ApiError'
import { authService } from '@/services/auth/authService'

import styles from './LoginPage.module.css'

/** The server's own floor for a password (`PasswordField`). */
export const MIN_PASSWORD_LENGTH = 12
const MAX_PASSWORD_LENGTH = 256
/** The server's bounds on a token; anything outside them cannot be a link it issued. */
const MIN_TOKEN_LENGTH = 16
const MAX_TOKEN_LENGTH = 200

export const INVALID_LINK_COPY =
  'This reset link can no longer be used. A link works once and expires after a short time. Ask for a new one below.'

/** What a refused reset means, in this screen's words -- never the server's. */
export function describeResetFailure(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.isRateLimited) {
      const wait = error.retryAfterSeconds
      return wait === null
        ? 'Too many attempts from here. Please wait before trying again.'
        : `Too many attempts from here. Please try again in ${wait} second${wait === 1 ? '' : 's'}.`
    }
    // The length is checked here before sending, so a 422 is the link itself: unknown, used,
    // expired or for a disabled account -- the server gives one answer for all four.
    if (error.status === 422) {
      return INVALID_LINK_COPY
    }
    if (error.status === 0) {
      return 'Could not reach the server. Check your connection and try again.'
    }
  }
  return 'The password could not be changed. Please try again shortly.'
}

/**
 * The token, from the link's FRAGMENT (`#token=...`).
 *
 * A browser sends no fragment in any request, so the token reaches no web-server access log,
 * proxy or Referer header; in a query string it would sit in the server's log, still usable,
 * for the life of the link.
 */
export function tokenFromFragment(hash: string): string | null {
  return new URLSearchParams(hash.startsWith('#') ? hash.slice(1) : hash).get('token')
}

function usableToken(token: string | null): token is string {
  return token !== null && token.length >= MIN_TOKEN_LENGTH && token.length <= MAX_TOKEN_LENGTH
}

/**
 * Choose a new password with the token from an e-mailed link (Stage MR).
 *
 * Success changes the password, ends every session the account had on every device and
 * spends the link; the screen says all three, because "why was I signed out on my phone?" is
 * the next question otherwise.
 */
export function ResetPasswordPage() {
  const location = useLocation()
  const navigate = useNavigate()
  // Read once, on arrival: the address is cleared below and the token must outlive that.
  const [token] = useState(() => tokenFromFragment(location.hash))

  // Then take it off the address bar, so it is not left in the history or on the screen.
  useEffect(() => {
    if (location.hash !== '') {
      navigate({ pathname: location.pathname, search: location.search }, { replace: true })
    }
  }, [location.hash, location.pathname, location.search, navigate])

  const passwordId = useId()
  const confirmId = useId()
  const errorId = useId()

  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [fieldErrors, setFieldErrors] = useState<{ password?: string; confirm?: string }>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [done, setDone] = useState(false)

  const validate = (): boolean => {
    const next: { password?: string; confirm?: string } = {}
    if (password.length < MIN_PASSWORD_LENGTH) {
      next.password = `Use at least ${MIN_PASSWORD_LENGTH} characters.`
    }
    if (confirm !== password) {
      next.confirm = 'The two passwords do not match.'
    }
    setFieldErrors(next)
    return Object.keys(next).length === 0
  }

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setFormError(null)
    if (!usableToken(token) || !validate()) {
      return
    }
    setSubmitting(true)
    try {
      await authService.confirmPasswordReset(token, password)
      setDone(true)
    } catch (error: unknown) {
      setFormError(describeResetFailure(error))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className={styles.screen}>
      <div className={styles.panel}>
        <div className={styles.brand}>
          <span className={styles.brandMark} aria-hidden="true">
            <Hotel size={18} strokeWidth={2.25} />
          </span>
          <span className={styles.brandText}>Hotel Intelligence</span>
        </div>

        <Card>
          <h1 className={styles.title}>Choose a new password</h1>

          {!usableToken(token) ? (
            <div className={styles.form}>
              <p className={styles.formError} role="alert">
                <AlertCircle className={styles.formErrorIcon} size={16} aria-hidden="true" />
                <span>
                  This page needs the link from the reset email, and the one used here is
                  incomplete. Open the link from the email again, or ask for a new one.
                </span>
              </p>
              <Link className={styles.textLink} to={ROUTES.forgotPassword}>
                Ask for a new reset link
              </Link>
            </div>
          ) : done ? (
            <div className={styles.form}>
              <p className={styles.sent} role="status">
                <CheckCircle2 className={styles.formErrorIcon} size={16} aria-hidden="true" />
                <span>
                  Your password has been changed. For your security, every device that was signed
                  in to this account has been signed out, and the link cannot be used again.
                </span>
              </p>
              <Link className={styles.textLink} to={ROUTES.login}>
                Sign in with the new password
              </Link>
            </div>
          ) : (
            <form className={styles.form} onSubmit={onSubmit} noValidate>
              <p className={styles.subtitle}>
                At least {MIN_PASSWORD_LENGTH} characters. A short sentence is easier to remember
                than a jumble, and harder to guess.
              </p>

              {formError !== null ? (
                <p className={styles.formError} role="alert" id={errorId}>
                  <AlertCircle className={styles.formErrorIcon} size={16} aria-hidden="true" />
                  <span>{formError}</span>
                </p>
              ) : null}

              <div className={styles.field}>
                <label className={styles.label} htmlFor={passwordId}>
                  New password
                </label>
                <input
                  id={passwordId}
                  className={`${styles.input} ${fieldErrors.password ? styles.inputInvalid : ''}`}
                  type="password"
                  name="new-password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  autoComplete="new-password"
                  autoFocus
                  required
                  minLength={MIN_PASSWORD_LENGTH}
                  maxLength={MAX_PASSWORD_LENGTH}
                  disabled={submitting}
                  aria-invalid={fieldErrors.password ? true : undefined}
                  aria-describedby={fieldErrors.password ? `${passwordId}-error` : undefined}
                />
                {fieldErrors.password ? (
                  <span className={styles.fieldError} id={`${passwordId}-error`}>
                    {fieldErrors.password}
                  </span>
                ) : null}
              </div>

              <div className={styles.field}>
                <label className={styles.label} htmlFor={confirmId}>
                  Repeat the new password
                </label>
                <input
                  id={confirmId}
                  className={`${styles.input} ${fieldErrors.confirm ? styles.inputInvalid : ''}`}
                  type="password"
                  name="confirm-password"
                  value={confirm}
                  onChange={(event) => setConfirm(event.target.value)}
                  autoComplete="new-password"
                  required
                  maxLength={MAX_PASSWORD_LENGTH}
                  disabled={submitting}
                  aria-invalid={fieldErrors.confirm ? true : undefined}
                  aria-describedby={fieldErrors.confirm ? `${confirmId}-error` : undefined}
                />
                {fieldErrors.confirm ? (
                  <span className={styles.fieldError} id={`${confirmId}-error`}>
                    {fieldErrors.confirm}
                  </span>
                ) : null}
              </div>

              <Button
                className={styles.submit}
                type="submit"
                variant="primary"
                size="lg"
                disabled={submitting}
              >
                {submitting ? 'Saving…' : 'Set new password'}
              </Button>
              {formError === INVALID_LINK_COPY ? (
                <Link className={styles.textLink} to={ROUTES.forgotPassword}>
                  Ask for a new reset link
                </Link>
              ) : null}
            </form>
          )}
        </Card>
      </div>
    </div>
  )
}
