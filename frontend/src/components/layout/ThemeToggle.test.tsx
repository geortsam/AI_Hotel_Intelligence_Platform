import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'

import { setTheme } from '@/lib/theme'
import { expectNoAxeViolations } from '@/test/axe'

import { ThemeToggle } from './ThemeToggle'

/**
 * The header's theme switch (2026-12-18). What is remembered, and when the system decides, is
 * `lib/theme.test.ts`'s; this holds the control: its name says what it will do, a press does
 * it, and the control keeps up with a theme applied from anywhere else.
 */

const root = document.documentElement

afterEach(() => {
  root.removeAttribute('data-theme')
  window.localStorage.clear()
})

describe('the theme switch', () => {
  it('names the theme it switches to, and switches to it', async () => {
    root.setAttribute('data-theme', 'light')
    const user = userEvent.setup()
    render(<ThemeToggle />)

    await user.click(screen.getByRole('button', { name: 'Switch to dark theme' }))
    expect(root).toHaveAttribute('data-theme', 'dark')

    await user.click(screen.getByRole('button', { name: 'Switch to light theme' }))
    expect(root).toHaveAttribute('data-theme', 'light')
  })

  it('keeps its name in step with a theme applied from elsewhere', () => {
    root.setAttribute('data-theme', 'light')
    render(<ThemeToggle />)

    act(() => {
      setTheme('dark')
    })

    expect(screen.getByRole('button', { name: 'Switch to light theme' })).toBeInTheDocument()
  })

  it('has no axe violations in either theme', async () => {
    root.setAttribute('data-theme', 'light')
    const { container } = render(<ThemeToggle />)
    await expectNoAxeViolations(container)

    act(() => {
      setTheme('dark')
    })
    await expectNoAxeViolations(container)
  })
})
