import { Link, type LinkProps } from 'react-router-dom'

import type { ButtonSize, ButtonVariant } from '@/components/ui/Button'

import styles from './Button.module.css'
import own from './LinkButton.module.css'

export interface LinkButtonProps extends LinkProps {
  readonly variant?: ButtonVariant
  readonly size?: ButtonSize
}

/**
 * A router link drawn as a button, for an action that is a place to go ("New booking"):
 * it keeps the link's semantics -- middle-click, open in a new tab, announced as a link --
 * and the button's look.
 */
export function LinkButton({
  variant = 'secondary',
  size = 'md',
  className,
  ...rest
}: LinkButtonProps) {
  const classes = [styles.button, styles[variant], styles[size], own.link, className]
    .filter(Boolean)
    .join(' ')
  return <Link className={classes} {...rest} />
}
