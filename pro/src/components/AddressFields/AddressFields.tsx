import { useId, useState } from 'react'
import type { UseFormRegisterReturn } from 'react-hook-form'

import type { AdresseData } from '@/apiClient/adresse/types'
import { FormLayout } from '@/components/FormLayout/FormLayout'
import { Button } from '@/design-system/Button/Button'
import { ButtonColor, ButtonVariant } from '@/design-system/Button/types'
import type { RequiredIndicator } from '@/design-system/common/types'
import fullBackIcon from '@/icons/full-back.svg'
import fullNextIcon from '@/icons/full-next.svg'
import { AddressSelect } from '@/ui-kit/form/AddressSelect/AddressSelect'

type AddressFieldsProps = {
  addressRegister: UseFormRegisterReturn
  label?: string
  description?: string
  error?: string
  disabled: boolean
  className?: string

  onAddressChosen: (address: AdresseData) => void

  manual?: boolean
  onManualChange?: (next: boolean) => void

  renderManual: (manualAddressId: string) => React.ReactNode
  requiredIndicator?: RequiredIndicator
}

export const AddressFields = ({
  addressRegister,
  label = 'Adresse postale',
  description,
  error,
  disabled = false,
  className,
  onAddressChosen,
  manual,
  onManualChange,
  renderManual,
  requiredIndicator = 'symbol',
}: AddressFieldsProps): JSX.Element => {
  const [internalManual, setInternalManual] = useState(false)
  const isManual = manual ?? internalManual
  const manualAddressId = useId()
  const automaticAddressId = useId()

  const setManual = (next: boolean) => {
    onManualChange?.(next)
    if (manual === undefined) {
      setInternalManual(next)
    }
  }

  return (
    <>
      <FormLayout.Row mdSpaceAfter>
        <AddressSelect
          id={automaticAddressId}
          {...addressRegister}
          className={className}
          disabled={disabled || isManual}
          error={!disabled && !isManual ? error : undefined}
          label={label}
          description={description}
          onAddressChosen={onAddressChosen}
          requiredIndicator={requiredIndicator}
        />
      </FormLayout.Row>
      <FormLayout.Row>
        <Button
          type="button"
          variant={ButtonVariant.TERTIARY}
          color={ButtonColor.NEUTRAL}
          aria-controls={isManual ? manualAddressId : automaticAddressId}
          aria-expanded={isManual}
          icon={isManual ? fullBackIcon : fullNextIcon}
          onClick={() => setManual(!isManual)}
          disabled={disabled}
          label={
            isManual
              ? 'Revenir à la sélection automatique'
              : 'Vous ne trouvez pas votre adresse ?'
          }
        />
        {isManual && renderManual?.(manualAddressId)}
      </FormLayout.Row>
    </>
  )
}
