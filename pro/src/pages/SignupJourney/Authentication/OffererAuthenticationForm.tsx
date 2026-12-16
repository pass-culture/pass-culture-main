import { useFormContext } from 'react-hook-form'

import { resetReactHookFormAddressFields } from '@/commons/utils/resetAddressFields'
import { AddressFields } from '@/components/AddressFields/AddressFields'
import { FormLayout } from '@/components/FormLayout/FormLayout'
import { OpenToPublicToggle } from '@/components/OpenToPublicToggle/OpenToPublicToggle'
import { ScrollToFirstHookFormErrorAfterSubmit } from '@/components/ScrollToFirstErrorAfterSubmit/ScrollToFirstErrorAfterSubmit'
import { TextInput } from '@/design-system/TextInput/TextInput'
import { AddressManual } from '@/ui-kit/form/AddressManual/AddressManual'

import { DEFAULT_OFFERER_FORM_VALUES } from '../constants'
import { useSignupJourneyContext } from '../SignupJourneyContext'
import type { Address } from '../types'

export interface OffererAuthenticationFormValues extends Address {
  siret: string
  publicName?: string
  addressAutocomplete: string
  'search-addressAutocomplete': string
  coords?: string
  manuallySetAddress?: boolean
  isOpenToPublic?: string
}

export const OffererAuthenticationForm = (): JSX.Element => {
  const { offerer: offererFromContext, initialAddress } =
    useSignupJourneyContext()
  const offerer = offererFromContext ?? DEFAULT_OFFERER_FORM_VALUES
  const hasAllInitialAddressPart =
    initialAddress?.street && initialAddress?.postalCode && initialAddress?.city

  const {
    watch,
    setValue,
    register,
    clearErrors,
    formState: { errors, disabled },
  } = useFormContext<OffererAuthenticationFormValues>()

  const manuallySetAddress = watch('manuallySetAddress')

  const toggleManuallySetAddress = () => {
    setValue('manuallySetAddress', !manuallySetAddress)

    resetReactHookFormAddressFields<OffererAuthenticationFormValues>(
      (name, defaultValue) => setValue(name, defaultValue)
    )
  }

  const notOpenToPublicLabel = hasAllInitialAddressPart
    ? 'Cette adresse postale ne sera pas visible.'
    : "Nous n'avons pas pu récupérer votre adresse automatiquement. Renseignez-en une pour continuer."

  return (
    <>
      <ScrollToFirstHookFormErrorAfterSubmit />
      <FormLayout.Section accessibleLabel="Informations du partenaire culturel">
        <FormLayout.Row mdSpaceAfter>
          <TextInput
            {...register('publicName')}
            label="Nom public"
            required={!offerer?.isDiffusible}
            requiredIndicator="explicit"
            description="Ce nom sera affiché sur le pass Culture."
            error={errors.publicName?.message}
          />
        </FormLayout.Row>
        <FormLayout.Row mdSpaceAfter>
          <OpenToPublicToggle
            error={errors.isOpenToPublic?.message}
            onChange={(e) => {
              clearErrors('isOpenToPublic')

              setValue('isOpenToPublic', e.target.value)
            }}
            isOpenToPublic={watch('isOpenToPublic')}
            overrideDescription="Sélectionnez une des options."
          />
        </FormLayout.Row>
        <AddressFields
          addressRegister={register('addressAutocomplete')}
          disabled={disabled}
          onAddressChosen={(addressData) => {
            setValue('street', addressData.address)
            setValue('postalCode', addressData.postalCode)
            setValue('city', addressData.city)
            setValue('latitude', addressData.latitude)
            setValue('longitude', addressData.longitude)
            setValue('banId', addressData.id)
            setValue('inseeCode', addressData.inseeCode)
          }}
          onManualChange={toggleManuallySetAddress}
          renderManual={() => <AddressManual />}
          description={
            watch('isOpenToPublic') === 'true'
              ? 'Cette adresse postale sera affichée sur le pass Culture.'
              : notOpenToPublicLabel
          }
          error={[errors.addressAutocomplete?.message, errors.street?.message]
            .join('\n')
            .trim()}
          manual={manuallySetAddress}
          requiredIndicator="explicit"
        />
      </FormLayout.Section>
    </>
  )
}
