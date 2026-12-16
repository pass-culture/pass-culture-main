import { useCallback } from 'react'
import { useNavigate } from 'react-router'

import { api } from '@/apiClient/api'
import { isError } from '@/apiClient/helpers'
import type { StructureDataBodyModel } from '@/apiClient/v1'
import { useAnalytics } from '@/app/App/analytics/firebase'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import { GET_DATA_ERROR_MESSAGE } from '@/commons/core/shared/constants'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import { unhumanizeSiret } from '@/commons/utils/siren'
import { SIGNUP_STEP_IDS } from '@/components/SignupStepper/constants'
import {
  SiretInputForm,
  type SiretInputFormValues,
} from '@/components/SiretInputForm/SiretInputForm'
import { Button } from '@/design-system/Button/Button'

import {
  DEFAULT_ACTIVITY_VALUES,
  DEFAULT_OFFERER_FORM_VALUES,
} from '../constants'
import commonStyles from '../SignupJourney.module.scss'
import {
  type Offerer as OffererType,
  useSignupJourneyContext,
} from '../SignupJourneyContext'
import {
  cleanSignupJourneyStorage,
  saveInitialAddressToStorage,
} from '../storage'

export const Offerer = (): JSX.Element => {
  const { logEvent } = useAnalytics()
  const snackBar = useSnackBar()
  const navigate = useNavigate()
  const {
    offerer: offererFromContext,
    setOfferer,
    setActivity,
    setInitialAddress,
  } = useSignupJourneyContext()
  const offerer: OffererType = offererFromContext ?? DEFAULT_OFFERER_FORM_VALUES

  const navigateToNextStep = useCallback(
    (hasVenueWithSiret: boolean): { to: string; path: string } => {
      const redirection = {
        to: hasVenueWithSiret
          ? SIGNUP_STEP_IDS.STRUCTURE_ATTACHEMENT
          : SIGNUP_STEP_IDS.STRUCTURE_IDENTIFICATION,
        path: hasVenueWithSiret
          ? '/inscription/structure/rattachement'
          : '/inscription/structure/identification',
      }
      void navigate(redirection.path)

      return redirection
    },
    [navigate]
  )

  const beforeCallCheck = (formValues: SiretInputFormValues): boolean => {
    // Check here if the siret we've just submitted is the same as already stored in localStorage
    // In that case, we don't need to fetch the siret data again and we can immediately redirect the user to the next step
    const storedOfferer = offerer

    if (
      storedOfferer.siret?.trim() === formValues.siret.trim() &&
      storedOfferer.siren
    ) {
      navigateToNextStep(storedOfferer.hasVenueWithSiret)
      return false
    }
    return true
  }

  const handleSiretData = async (
    formValues: SiretInputFormValues,
    offererSiretData: StructureDataBodyModel
  ): Promise<void> => {
    const formattedSiret = unhumanizeSiret(formValues.siret)

    try {
      const venueOfOffererProvidersResponse =
        await api.getVenuesOfOffererFromSiret({
          path: { siret: formattedSiret },
        })

      // Covers when the user came BACK there after having reached the "activity" step once.
      // When back here, he decides to set ANOTHER siret, we must then clear the previous context data and storage as it's outdated
      const previousOfferer = offerer
      const isDifferentValidatedSiret =
        previousOfferer.siret?.trim() !== formValues.siret.trim() &&
        Boolean(previousOfferer.siren)
      if (isDifferentValidatedSiret) {
        setActivity(DEFAULT_ACTIVITY_VALUES)
        cleanSignupJourneyStorage()
      }

      const addressValues = {
        street: offererSiretData.location?.street ?? '',
        city: offererSiretData.location?.city ?? '',
        latitude: offererSiretData.location
          ? Number.parseFloat(String(offererSiretData.location.latitude))
          : null,
        longitude: offererSiretData.location
          ? Number.parseFloat(String(offererSiretData.location.longitude))
          : null,
        postalCode: offererSiretData.location?.postalCode ?? '',
        inseeCode: offererSiretData.location?.inseeCode ?? null,
        banId: offererSiretData.location?.banId ?? null,
      }

      const initialAddressData = {
        ...addressValues,
        addressAutocomplete:
          `${addressValues?.street} ${addressValues?.postalCode} ${addressValues?.city}`.trim(),
        'search-addressAutocomplete':
          `${addressValues?.street} ${addressValues?.postalCode} ${addressValues?.city}`.trim(),
      }
      saveInitialAddressToStorage(initialAddressData)
      setInitialAddress(initialAddressData)

      const hasVenueWithSiret = venueOfOffererProvidersResponse.venues.some(
        (venue) => venue.siret === formattedSiret
      )

      const offererData = {
        ...formValues,
        name: offererSiretData.name ?? '',
        ...addressValues,
        hasVenueWithSiret,
        apeCode: offererSiretData.apeCode ?? undefined,
        siren:
          venueOfOffererProvidersResponse.offererSiren ??
          offererSiretData.siren,
        isDiffusible: offererSiretData.isDiffusible,
        isOpenToPublic: isDifferentValidatedSiret
          ? undefined
          : previousOfferer.isOpenToPublic,
      } satisfies OffererType

      setOfferer(offererData)

      const { to } = navigateToNextStep(hasVenueWithSiret)

      logEvent(Events.CLICKED_ONBOARDING_FORM_NAVIGATION, {
        from: location.pathname,
        to,
        used: 'Continuer',
      })
    } catch (error) {
      snackBar.error(
        isError(error)
          ? error.message || 'Une erreur est survenue'
          : GET_DATA_ERROR_MESSAGE
      )
      return
    }
  }

  const submitElement = (isSubmitting: boolean) => (
    <div className={commonStyles['next-actions-center']}>
      <Button type="submit" label="Continuer" disabled={isSubmitting} />
    </div>
  )

  return (
    <>
      <h1 className={commonStyles['title']}>Votre numéro SIRET</h1>
      <p className={commonStyles['subheading-description']}>
        Le SIRET est un identifiant à 14 chiffres attribué à chaque structure.
        Vous le trouverez sur vos documents administratifs (avis de situation
        SIRENE, factures, contrats).
      </p>
      <SiretInputForm
        submitElement={submitElement}
        initialValues={{
          siret: offerer?.siret || DEFAULT_OFFERER_FORM_VALUES.siret,
        }}
        checkShouldSubmit={beforeCallCheck}
        handleSiretData={handleSiretData}
      />
    </>
  )
}

// Lazy-loaded by react-router
// ts-unused-exports:disable-next-line
export const Component = Offerer
