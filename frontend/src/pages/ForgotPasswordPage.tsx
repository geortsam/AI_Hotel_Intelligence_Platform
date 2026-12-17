import { AlertCircle, Hotel, MailCheck } from 'lucide-react'
import { useId, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { ROUTES } from '@/router/routes'
import { ApiError } from '@/services/api/ApiError'
import { authService } from '@/services/auth/authService'

import styles from './LoginPage.module.css'

/** What a refused request means, in this screen's words -- never the server's. */
export function describeResetRequestFailure(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.isRateLimited) {
      const wait = error.retryAfterSeconds
      return wait === null
        ? 'Too many reset requests from here. Please wait before asking again.'
        : `Too many reset requests from here. Please try again in ${wait} second${wait === 1 ? '' : 's'}.`
    }
    if (error.status === 422) {
      return 'Enter the email address your account uses.'
    }
    if (error.status === 0) {
      return 'Could not reach the server. Check your connection and try again.'
    }
  }
  return 'The request could not be completed. Please try again shortly.'
}

/**
 * Forgotten password: ask for a reset link to be e-mailed (Stage MR, R1.2 reopened).
 *
 * ## The answer never says whether the address has an account
 *
 * The server answers every well-formed request the same way, so this screen confirms in words
 * that fit both cases -- "if an account uses this address". Saying "no account found" would
 * turn the form into a way to test which addresses are customers of the property.
 */
export function ForgotPasswordPage() {
  const emailId = useId()
  const errorId = useId()

  const [email, setEmail] = useState('')
  const [fieldError, setFieldError] = useState<string | null>(null)
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [sentTo, setSentTo] = useState<string | null>(null)

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setFormError(null)
    const address = email.trim()
    if (address === '') {
      setFieldError('Enter your email address.')
      return
    }
    setFieldError(null)
    setSubmitting(true)
    try {
      await authService.requestPasswordReset(address)
      setSentTo(address)
    } catch (error: unknown) {
      setFormError(describeResetRequestFailure(error))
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
          <h1 className={styles.title}>Reset your password</h1>

          {sentTo !== null ? (
            <div className={styles.form}>
              <p className={styles.sent} role="status">
                <MailCheck className={styles.formErrorIcon} size={16} aria-hidden="true" />
                <span>
                  If an account uses <strong>{sentTo}</strong>, a link to choose a new password
                  is on its way. It works once and expires soon; if it has expired, ask for
                  another.
                </span>
              </p>
              <p className={styles.subtitle}>
                Nothing arrived? Check the spam folder, or make sure this is the address your
                account was created with.
              </p>
              <Link className={styles.textLink} to={ROUTES.login}>
                Back to sign in
              </Link>
            </div>
          ) : (
            <>
              <p className={styles.subtitle}>
                Enter the email address you sign in with, and we will send you a link to choose a
                new password.
              </p>
              <form className={styles.form} onSubmit={onSubmit} noValidate>
                {formError !== null ? (
                  <p className={styles.formError} role="alert" id={errorId}>
                    <AlertCircle className={styles.formErrorIcon} size={16} aria-hidden="true" />
                    <span>{formError}</span>
                  </p>
                ) : null}

                <div className={styles.field}>
                  <label className={styles.label} htmlFor={emailId}>
                    Email address
                  </label>
                  <input
                    id={emailId}
                    className={`${styles.input} ${fieldError ? styles.inputInvalid : ''}`}
                    type="email"
                    name="email"
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    autoComplete="username"
                    autoFocus
                    required
                    maxLength={254}
                    disabled={submitting}
                    aria-invalid={fieldError ? true : undefined}
                    aria-describedby={fieldError ? `${emailId}-error` : undefined}
                  />
                  {fieldError ? (
                    <span className={styles.fieldError} id={`${emailId}-error`}>
                      {fieldError}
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
                  {submitting ? 'Sending…' : 'Send reset link'}
                </Button>
                <Link className={styles.textLink} to={ROUTES.login}>
                  Back to sign in
                </Link>
              </form>
            </>
          )}
        </Card>
      </div>
    </div>
  )
}
