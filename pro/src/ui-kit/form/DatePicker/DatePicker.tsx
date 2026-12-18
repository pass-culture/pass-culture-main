import React, { type ForwardedRef, useId } from 'react'

import { FieldFooter } from '@/design-system/common/FieldFooter/FieldFooter'
import type { RequiredIndicator } from '@/design-system/common/types'
import { BaseDatePicker } from '@/ui-kit/form/shared/BaseDatePicker/BaseDatePicker'

import styles from './DatePicker.module.scss'

type DatePickerProps = {
  disabled?: boolean
  required?: boolean
  maxDate?: Date
  /** Name of the input. Used for identifying it in an uncontrolled form, and for referencing the error */
  name: string
  label: string | React.ReactNode
  minDate?: Date
  onChange?: React.InputHTMLAttributes<HTMLInputElement>['onChange']
  onBlur?: React.FocusEventHandler<HTMLInputElement>
  /** What type of required indicator is displayed */
  requiredIndicator?: RequiredIndicator
  error?: string
  value?: string
  className?: string
  subTitle?: string
  pickerClassName?: string
}

export const DatePicker = React.forwardRef(
  (
    {
      error,
      disabled,
      maxDate,
      minDate,
      onChange,
      required,
      onBlur,
      name,
      value,
      label,
      requiredIndicator = 'symbol',
      className,
      subTitle,
      pickerClassName,
    }: DatePickerProps,
    ref: ForwardedRef<HTMLInputElement>
  ) => {
    const inputId = useId()
    const errorId = useId()
    const subTitleId = useId()
    const describedBy = [subTitle && subTitleId, error && errorId]
      .filter(Boolean)
      .join(' ')

    return (
      <div className={className}>
        <div>
          <label htmlFor={inputId} className={styles['label']}>
            {label}
            {required && requiredIndicator === 'symbol' ? <>&nbsp;*</> : ''}
          </label>
          {subTitle && (
            <p id={subTitleId} className={styles['subtitle']}>
              {subTitle}
            </p>
          )}
          <BaseDatePicker
            data-testid={name}
            name={name}
            id={inputId}
            hasError={Boolean(error)}
            disabled={disabled}
            maxDate={maxDate}
            minDate={minDate}
            onChange={onChange}
            aria-required={required}
            onBlur={onBlur}
            value={value}
            aria-describedby={describedBy || undefined}
            ref={ref}
            className={pickerClassName}
          />
        </div>
        <FieldFooter error={error} errorId={errorId} />
      </div>
    )
  }
)

DatePicker.displayName = 'DatePicker'
