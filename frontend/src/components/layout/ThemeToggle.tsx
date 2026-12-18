import { Moon, Sun } from 'lucide-react'

import { Button } from '@/components/ui/Button'
import { setTheme, useTheme } from '@/lib/theme'

/**
 * The theme switch in the header (2026-12-18).
 *
 * One button whose name says what it does -- "Switch to dark theme" -- and whose icon shows the
 * theme it switches to. Not a pressed/unpressed toggle: that pattern needs a name that stays
 * the same in both states, and "dark theme, pressed" says less than the action does. What is
 * remembered, and for how long, is `lib/theme.ts`'s rule.
 */
export function ThemeToggle() {
  const theme = useTheme()
  const next = theme === 'dark' ? 'light' : 'dark'

  return (
    <Button
      variant="ghost"
      size="sm"
      iconOnly
      aria-label={`Switch to ${next} theme`}
      onClick={() => {
        setTheme(next)
      }}
    >
      {next === 'dark' ? <Moon size={16} aria-hidden="true" /> : <Sun size={16} aria-hidden="true" />}
    </Button>
  )
}
