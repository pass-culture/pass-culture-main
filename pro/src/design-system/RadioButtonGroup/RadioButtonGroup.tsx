import cn from 'classnames'
import { useId } from 'react'

import { useFormLayoutSideComponentDescribedBy } from '@/commons/context/FormLayoutSideComponentContext/FormLayoutSideComponentContext'
import { assertOrFrontendError } from '@/commons/errors/assertOrFrontendError'
import {
  RadioButton,
  type RadioButtonAsset,
  type RadioButtonProps,
  type RadioButtonSizing,
  type RadioButtonVariant,
} from '@/design-system/RadioButton/RadioButton'
import fullErrorIcon from '@/icons/full-error.svg'
import { SvgIcon } from '@/ui-kit/SvgIcon/SvgIcon'

import styles from './RadioButtonGroup.module.scss'

type RadioButtonGroupLayoutProps =
  | {
      /** Display style of the radio button group, defaults to 'vertical' */
      display?: 'horizontal' | 'vertical'
      /** Sizing of the radio buttons (applied to all), defaults to 'fill' */
      sizing?: RadioButtonSizing
    }
  | {
      /** Lays options out in equal-width columns, radio buttons always fill their cell */
      display: 'grid'
      sizing?: never
    }

export type RadioButtonGroupProps = RadioButtonGroupLayoutProps & {
  /** Name of the radio button group, binding all radio buttons together */
  name: string
  /** Label for the radio button group */
  label: React.ReactNode
  /** List of options as radio buttons */
  options: Array<Omit<RadioButtonProps, 'name'>>
  description?: string
  /** Error message for the radio button group */
  error?: string
  /** Variant of the radio buttons (applied to all), defaults to 'default' */
  variant?: RadioButtonVariant
  /** Asset of the radio buttons (applied to all), displayed when variant is 'detailed' */
  asset?: RadioButtonAsset
  /** Selected option, required if the group is non-controlled */
  checkedOption?: string
  /** If the radio button group is disabled, making all options unselectable */
  disabled?: boolean
  /** Event handler for change */
  onChange?: (event: React.ChangeEvent<HTMLInputElement>) => void
  /** Event handler for blur */
  onBlur?: (event: React.FocusEvent<HTMLInputElement>) => void
  describedBy?: string
  hideLabel?: boolean
}

export const RadioButtonGroup = ({
  name,
  label,
  options,
  description,
  error,
  variant = 'default',
  sizing = 'fill',
  display = 'vertical',
  disabled = false,
  checkedOption,
  asset,
  onChange,
  onBlur,
  describedBy,
  hideLabel,
}: RadioButtonGroupProps): JSX.Element => {
  const formLayoutDescribedBy = useFormLayoutSideComponentDescribedBy()
  const errorId = useId()
  const descriptionId = useId()
  const describedByIds = [
    error ? errorId : '',
    description ? descriptionId : '',
    describedBy ?? '',
    formLayoutDescribedBy ?? '',
  ]
    .filter(Boolean)
    .join(' ')

  const isStringLabel = typeof label === 'string'

  // Ensure all options have distinct values, which is natural
  // for radio buttons but also a requirement since they are used as unique keys.
  const values = options.map((option) => option.value)
  assertOrFrontendError(
    new Set(values).size === values.length,
    'RadioButtonGroup options must have unique values.'
  )

  const itemSizing = display === 'grid' ? 'fill' : sizing

  return (
    <fieldset
      aria-describedby={describedByIds || undefined}
      aria-invalid={!!error || undefined}
      className={cn(styles['radio-button-group'], {
        [styles['label-as-text']]: isStringLabel,
      })}
    >
      <legend
        className={cn(styles['radio-button-group-legend'], {
          [styles['visually-hidden']]: hideLabel,
        })}
      >
        {label}
      </legend>
      <div className={styles['radio-button-group-header']}>
        {description && (
          <p
            id={descriptionId}
            className={styles['radio-button-group-description']}
            // Description might change based on selection,
            // so an aria-live is needed to announce changes.
            aria-live="polite"
          >
            {description}
          </p>
        )}
        <div role="alert" id={errorId}>
          {error && (
            <p className={styles['radio-button-group-error']}>
              <SvgIcon
                className={styles['radio-button-group-error-icon']}
                src={fullErrorIcon}
                alt="Erreur"
              />
              {error}
            </p>
          )}
        </div>
      </div>
      <div
        className={cn(
          styles['radio-button-group-options'],
          styles[`display-${display}`],
          styles[`sizing-${itemSizing}`],
          styles[`variant-${variant}`]
        )}
      >
        {options.map((optionProps) => (
          <div
            className={styles['radio-button-group-option']}
            key={optionProps.value}
          >
            <RadioButton
              name={name}
              variant={variant}
              sizing={itemSizing}
              aria-invalid={!!error || undefined}
              disabled={disabled}
              hasError={!!error}
              onChange={onChange}
              onBlur={onBlur}
              asset={asset}
              {...optionProps}
              {...(onChange && {
                checked: checkedOption === optionProps.value,
              })}
            />
          </div>
        ))}
      </div>
    </fieldset>
  )
}
