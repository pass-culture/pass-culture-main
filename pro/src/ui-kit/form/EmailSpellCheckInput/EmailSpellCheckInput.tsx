import {
  type ForwardedRef,
  forwardRef,
  useImperativeHandle,
  useRef,
  useState,
} from 'react'

import { Banner } from '@/design-system/Banner/Banner'
import { Button } from '@/design-system/Button/Button'
import { ButtonColor, ButtonVariant } from '@/design-system/Button/types'
import {
  TextInput,
  type TextInputProps,
} from '@/design-system/TextInput/TextInput'
import fullNextIcon from '@/icons/full-next.svg'
import { suggestEmail } from '@/ui-kit/form/EmailSpellCheckInput/suggestEmail'

import styles from './EmailSpellCheckInput.module.scss'

type EmailSpellCheckInputProps = {
  name: string
  description: string
  label: string
  onApplyTip(tip: string): void
  required?: boolean
  requiredIndicator: TextInputProps['requiredIndicator'] | undefined
  error?: string
  onBlur?: (event: React.FocusEvent<HTMLInputElement>) => void
}

export const EmailSpellCheckInput = forwardRef(
  (
    {
      name,
      description,
      label,
      onApplyTip,
      required,
      requiredIndicator,
      error,
      ...props
    }: EmailSpellCheckInputProps,
    ref: ForwardedRef<HTMLInputElement>
  ): JSX.Element => {
    const [emailValidationTip, setEmailValidationTip] = useState<
      string | null
    >()
    const inputRef = useRef<HTMLInputElement>(null)

    useImperativeHandle(ref, () => inputRef.current as HTMLInputElement)

    const handleEmailValidationOnBlur = (
      event: React.FocusEvent<HTMLInputElement>
    ) => {
      const fieldValue = event.target.value
      if (fieldValue.length > 0) {
        const suggestion = suggestEmail(fieldValue.toString(), !!error)
        if (suggestion) {
          setEmailValidationTip(suggestion)
        } else {
          resetEmailValidation()
        }
      }

      props.onBlur?.(event) // Don't forget to invoke props.onBlur() if it's defined to not break external uses of onBlur()
    }
    const resetEmailValidation = () => {
      setEmailValidationTip(null)
    }

    return (
      <>
        <TextInput
          ref={inputRef}
          label={label}
          name={name}
          description={description}
          autoComplete="email"
          required={required}
          requiredIndicator={requiredIndicator}
          error={error}
          {...props}
          onBlur={handleEmailValidationOnBlur} // Override props.onBlur() to handle internal behavior that shows the tip
        />
        {/* Always rendered so that screen readers announce the suggestion */}
        <div aria-live="polite">
          {emailValidationTip && (
            <div className={styles['email-validation-error']}>
              <Banner
                description={
                  <>
                    <p>Voulez-vous plutôt dire {emailValidationTip} ?</p>
                    {/* Can't this be added as an action ? (needs href optional) */}
                    <Button
                      variant={ButtonVariant.TERTIARY}
                      color={ButtonColor.NEUTRAL}
                      icon={fullNextIcon}
                      onClick={() => {
                        onApplyTip(emailValidationTip)
                        resetEmailValidation()
                        inputRef.current?.focus()
                      }}
                      label="Appliquer la modification"
                    />
                  </>
                }
                title="Correction suggérée"
              />
            </div>
          )}
        </div>
      </>
    )
  }
)

EmailSpellCheckInput.displayName = 'EmailSpellCheckInput'
