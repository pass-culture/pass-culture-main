import cx from 'classnames'
import type { Ref } from 'react'

import { Button } from '@/design-system/Button/Button'
import type { ButtonProps } from '@/design-system/Button/types'

import styles from './Separator.module.scss'

type SeparatorBaseProps = {
  /**
   * Custom CSS class, used by the parent to set the spacing around the separator.
   * The separator has no built-in margin.
   */
  className?: string
}

type SeparatorWithoutContentProps = SeparatorBaseProps & {
  /**
   * The thickness of the line.
   * @default 'thin'
   */
  weight?: 'thin' | 'bold'
  label?: never
  button?: never
  ref?: never
}

type SeparatorWithLabelProps = SeparatorBaseProps & {
  /**
   * Only the thin weight can carry a central content.
   */
  weight?: 'thin'
  /**
   * A short text displayed in the middle of the line (e.g. "ou").
   */
  label: string
  button?: never
  ref?: never
}

type SeparatorWithButtonProps = SeparatorBaseProps & {
  /**
   * Only the thin weight can carry a central content.
   */
  weight?: 'thin'
  label?: never
  /**
   * The props of a design system button displayed in the middle of the line.
   * Every button variant is allowed.
   */
  button: ButtonProps
  /**
   * Ref forwarded to the central button.
   */
  ref?: Ref<HTMLButtonElement>
}

export type SeparatorProps =
  | SeparatorWithoutContentProps
  | SeparatorWithLabelProps
  | SeparatorWithButtonProps

/**
 * A non-interactive visual line that separates two adjacent content areas.
 * It can carry a central content (a short text or a button) that splits the line in two.
 *
 * @example
 * <Separator />
 * <Separator weight="bold" />
 * <Separator label="ou" />
 * <Separator button={{ label: 'Ajouter', variant: ButtonVariant.SECONDARY }} />
 */
export const Separator = ({
  weight = 'thin',
  label,
  button,
  className,
  ref,
}: SeparatorProps): JSX.Element => {
  if (!label && !button) {
    return <hr className={cx(styles.separator, styles[weight], className)} />
  }

  return (
    <div className={cx(styles['separator-with-content'], className)}>
      <div aria-hidden="true" className={styles.line} />
      {button ? (
        <Button ref={ref} {...button} />
      ) : (
        <p className={styles.label}>{label}</p>
      )}
      <div aria-hidden="true" className={styles.line} />
    </div>
  )
}
