import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation, type RouteObject } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'

import { ForgotPasswordPage, describeResetRequestFailure } from '@/pages/ForgotPasswordPage'
import { LoginPage } from '@/pages/LoginPage'
import {
  INVALID_LINK_COPY,
  ResetPasswordPage,
  describeResetFailure,
} from '@/pages/ResetPasswordPage'
import { ROUTES } from '@/router/routes'
import { ApiError } from '@/services/api/ApiError'
import { expectNoAxeViolations } from '@/test/axe'
import { clearStoredToken, installFetchStub, renderWithAuth, type FetchStub } from '@/test/harness'

/**
 * Password reset (Stage MR, R1.2 reopened): the request for a link, the new password, and the
 * way from the sign-in screen to both.
 *
 * Pinned: both requests are anonymous and carry no cookies; the request screen's answer never
 * says whether an address has an account; and a refused link is explained in the screen's own
 * words, with the way to a new one.
 */

// Obviously synthetic: 43 URL-safe characters, as the server issues them.
const TOKEN = 'test-only-reset-token-0123456789abcdefghijk'
const NEW_PASSWORD = 'a long enough test passphrase'

let fetchStub: FetchStub

const routes: RouteObject[] = [
  { path: ROUTES.login, element: <LoginPage /> },
  { path: ROUTES.forgotPassword, element: <ForgotPasswordPage /> },
  { path: ROUTES.resetPassword, element: <ResetPasswordPage /> },
]

function renderAt(entry: string) {
  return renderWithAuth(routes, { initialEntries: [entry] })
}

function lastPost(path: string) {
  return [...fetchStub.calls]
    .reverse()
    .find(
      (call) =>
        call.method === 'POST' && new URL(call.url, 'http://localhost').pathname === `/api/v1${path}`,
    )
}

beforeEach(() => {
  fetchStub = installFetchStub()
  clearStoredToken()
  fetchStub.on('POST', '/auth/password-reset/confirm', { status: 204 })
  fetchStub.on('POST', '=/api/v1/auth/password-reset', { status: 202 })
})

afterEach(() => {
  fetchStub.restore()
  clearStoredToken()
})

describe('from the sign-in screen', () => {
  it('links to the reset request', async () => {
    const user = userEvent.setup()
    renderAt(ROUTES.login)

    await user.click(await screen.findByRole('link', { name: 'Forgot your password?' }))

    expect(await screen.findByRole('heading', { name: 'Reset your password' })).toBeInTheDocument()
  })
})

describe('asking for a reset link', () => {
  it('sends the address alone, anonymously and without cookies', async () => {
    const user = userEvent.setup()
    renderAt(ROUTES.forgotPassword)

    await user.type(await screen.findByLabelText('Email address'), '  ada@example.test ')
    await user.click(screen.getByRole('button', { name: 'Send reset link' }))

    await screen.findByRole('status')
    const post = lastPost('/auth/password-reset')!
    expect(JSON.parse(post.body!)).toEqual({ email: 'ada@example.test' })
    expect(post.credentials).toBe('omit')
    expect(post.authorization).toBeNull()
    expect(post.csrf).toBeNull()
  })

  it('answers in words that fit an address with an account and one without', async () => {
    const user = userEvent.setup()
    renderAt(ROUTES.forgotPassword)

    await user.type(await screen.findByLabelText('Email address'), 'nobody@example.test')
    await user.click(screen.getByRole('button', { name: 'Send reset link' }))

    const status = await screen.findByRole('status')
    expect(status).toHaveTextContent(/If an account uses nobody@example\.test/)
    expect(document.body.textContent).not.toMatch(/no account|not found|does not exist/i)
  })

  it('asks for an address before sending anything', async () => {
    const user = userEvent.setup()
    renderAt(ROUTES.forgotPassword)

    await user.click(await screen.findByRole('button', { name: 'Send reset link' }))

    expect(await screen.findByText('Enter your email address.')).toBeInTheDocument()
    expect(lastPost('/auth/password-reset')).toBeUndefined()
  })

  it('says how long to wait when the server limits the requests', async () => {
    const user = userEvent.setup()
    fetchStub.on('POST', '=/api/v1/auth/password-reset', {
      status: 429,
      headers: { 'Retry-After': '42' },
      body: { error: { code: 'RATE_LIMITED', message: 'Too many.', details: [] } },
    })
    renderAt(ROUTES.forgotPassword)

    await user.type(await screen.findByLabelText('Email address'), 'ada@example.test')
    await user.click(screen.getByRole('button', { name: 'Send reset link' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/try again in 42 seconds/)
  })

  it('describes each refusal in its own words', () => {
    expect(describeResetRequestFailure(new ApiError(422, 'VALIDATION_ERROR', 'x'))).toBe(
      'Enter the email address your account uses.',
    )
    expect(describeResetRequestFailure(new ApiError(0, ApiError.NETWORK_CODE, 'x'))).toMatch(
      /Could not reach the server/,
    )
    expect(describeResetRequestFailure(new Error('boom'))).toMatch(/could not be completed/)
  })
})

describe('choosing the new password', () => {
  it('sends the token and the password once, anonymously, and says what it did', async () => {
    const user = userEvent.setup()
    renderAt(`${ROUTES.resetPassword}#token=${TOKEN}`)

    await user.type(await screen.findByLabelText('New password'), NEW_PASSWORD)
    await user.type(screen.getByLabelText('Repeat the new password'), NEW_PASSWORD)
    await user.click(screen.getByRole('button', { name: 'Set new password' }))

    const status = await screen.findByRole('status')
    expect(status).toHaveTextContent(/password has been changed/)
    expect(status).toHaveTextContent(/every device .* has been signed out/)
    const post = lastPost('/auth/password-reset/confirm')!
    expect(JSON.parse(post.body!)).toEqual({ token: TOKEN, new_password: NEW_PASSWORD })
    expect(post.credentials).toBe('omit')
    expect(screen.getByRole('link', { name: 'Sign in with the new password' })).toHaveAttribute(
      'href',
      ROUTES.login,
    )
  })

  it('takes the token from the link’s fragment, then clears it from the address', async () => {
    const user = userEvent.setup()
    // The address the router holds, shown beside the page so the test can read it.
    function Address() {
      const { pathname, search, hash } = useLocation()
      return <span data-testid="address">{pathname + search + hash}</span>
    }
    renderWithAuth(
      [{ path: ROUTES.resetPassword, element: (<><ResetPasswordPage /><Address /></>) }],
      { initialEntries: [`${ROUTES.resetPassword}#token=${TOKEN}`] },
    )

    await user.type(await screen.findByLabelText('New password'), NEW_PASSWORD)
    expect(screen.getByTestId('address')).toHaveTextContent(new RegExp(`^${ROUTES.resetPassword}$`))
    await user.type(screen.getByLabelText('Repeat the new password'), NEW_PASSWORD)
    await user.click(screen.getByRole('button', { name: 'Set new password' }))

    await screen.findByRole('status')
    expect(JSON.parse(lastPost('/auth/password-reset/confirm')!.body!).token).toBe(TOKEN)
  })

  it('does not take a token from the query string, where server logs would keep it', async () => {
    renderAt(`${ROUTES.resetPassword}?token=${TOKEN}`)

    expect(await screen.findByRole('alert')).toHaveTextContent(/link .* is incomplete/)
    expect(screen.queryByLabelText('New password')).toBeNull()
  })

  it('checks the length and the repeat before sending', async () => {
    const user = userEvent.setup()
    renderAt(`${ROUTES.resetPassword}#token=${TOKEN}`)

    await user.type(await screen.findByLabelText('New password'), 'short')
    await user.type(screen.getByLabelText('Repeat the new password'), 'shorter')
    await user.click(screen.getByRole('button', { name: 'Set new password' }))

    expect(await screen.findByText('Use at least 12 characters.')).toBeInTheDocument()
    expect(screen.getByText('The two passwords do not match.')).toBeInTheDocument()
    expect(screen.getByLabelText('New password')).toHaveAttribute('aria-invalid', 'true')
    expect(lastPost('/auth/password-reset/confirm')).toBeUndefined()
  })

  it('explains a spent or expired link and offers a new one', async () => {
    const user = userEvent.setup()
    fetchStub.on('POST', '/auth/password-reset/confirm', {
      status: 422,
      body: { error: { code: 'VALIDATION_ERROR', message: 'Invalid link.', details: [] } },
    })
    renderAt(`${ROUTES.resetPassword}#token=${TOKEN}`)

    await user.type(await screen.findByLabelText('New password'), NEW_PASSWORD)
    await user.type(screen.getByLabelText('Repeat the new password'), NEW_PASSWORD)
    await user.click(screen.getByRole('button', { name: 'Set new password' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(INVALID_LINK_COPY)
    expect(screen.getByRole('link', { name: 'Ask for a new reset link' })).toHaveAttribute(
      'href',
      ROUTES.forgotPassword,
    )
  })

  it('does not offer a form for a link without a usable token', async () => {
    renderAt(`${ROUTES.resetPassword}#token=short`)

    expect(await screen.findByRole('alert')).toHaveTextContent(/link .* is incomplete/)
    expect(screen.queryByLabelText('New password')).toBeNull()
    expect(screen.getByRole('link', { name: 'Ask for a new reset link' })).toBeInTheDocument()
  })

  it('describes each refusal in its own words', () => {
    expect(describeResetFailure(new ApiError(422, 'VALIDATION_ERROR', 'x'))).toBe(INVALID_LINK_COPY)
    expect(describeResetFailure(new ApiError(0, ApiError.NETWORK_CODE, 'x'))).toMatch(
      /Could not reach the server/,
    )
    expect(describeResetFailure(new Error('boom'))).toMatch(/could not be changed/)
  })
})

describe('accessibility', () => {
  it.each([
    ['the request screen', ROUTES.forgotPassword, 'Reset your password'],
    ['the new-password screen', `${ROUTES.resetPassword}#token=${TOKEN}`, 'Choose a new password'],
  ])('%s has no violations', async (_name, entry, heading) => {
    renderAt(entry)
    await screen.findByRole('heading', { name: heading })

    await expectNoAxeViolations()
  })
})

