import { yupResolver } from '@hookform/resolvers/yup'
import { useCallback, useState } from 'react'
import { useForm } from 'react-hook-form'

import type { StructureDataBodyModel } from '@/apiClient/v1'
import { useAnalytics } from '@/app/App/analytics/firebase'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import {
  useCheckSiret,
  useGetSiretData,
} from '@/commons/core/Venue/hooks/useSiretData'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import { unhumanizeSiret } from '@/commons/utils/siren'
import { FormLayout } from '@/components/FormLayout/FormLayout'
import { Banner } from '@/design-system/Banner/Banner'
import { Link } from '@/design-system/Link/Link'
import { LinkColor, LinkSize } from '@/design-system/Link/types'
import { TextInput } from '@/design-system/TextInput/TextInput'
import fullLinkIcon from '@/icons/full-link.svg'

import { BannerInvisibleSiren } from './BannerInvisibleSiren/BannerInvisibleSiren'
import { validationSchema } from './validationSchema'

export interface SiretInputFormValues {
  siret: string
}

type SiretInputProps = {
  submitElement: (isSubmitting: boolean) => JSX.Element
  initialValues: SiretInputFormValues
  checkShouldSubmit?: (formValues: SiretInputFormValues) => boolean
  handleSiretData?: (
    formValues: SiretInputFormValues,
    offererSiretData: StructureDataBodyModel
  ) => void
  onSiretChecked?: (formValues: SiretInputFormValues) => void
}

export const SiretInputForm = ({
  initialValues,
  submitElement,
  checkShouldSubmit,
  handleSiretData,
  onSiretChecked,
}: SiretInputProps): JSX.Element => {
  const { logEvent } = useAnalytics()

  const snackBar = useSnackBar()
  const getSiretData = useGetSiretData()
  const checkSiret = useCheckSiret()
  const [showInvisibleBanner, setShowInvisibleBanner] = useState<boolean>(false)

  const hookForm = useForm({
    resolver: yupResolver(validationSchema),
    values: initialValues,
    mode: 'onBlur',
  })

  const {
    register,
    setValue,
    handleSubmit,
    setError,
    setFocus,
    watch,
    formState: { errors, isSubmitting },
  } = hookForm

  const onSubmit = async (formValues: SiretInputFormValues) => {
    const shouldSubmit =
      checkShouldSubmit === undefined || checkShouldSubmit?.(formValues)

    if (!shouldSubmit) {
      return
    }

    // The submit button is disabled during the request: keep the focus on the
    // field, where the errors are reported (snackbars give it back on close).
    setFocus('siret')

    try {
      if (handleSiretData) {
        // If we're here, it means the siret we've just submitted is different from the one already stored in localStorage

        const offererSiretData = await getSiretData(
          unhumanizeSiret(formValues.siret)
        )

        if (!offererSiretData) {
          snackBar.error('Une erreur est survenue')
          return
        }

        handleSiretData(formValues, offererSiretData)
      } else if (onSiretChecked) {
        await checkSiret(unhumanizeSiret(formValues.siret))
        onSiretChecked?.(formValues)
      }
    } catch (error) {
      if (error instanceof Error) {
        setShowInvisibleBanner(
          error.message ===
            "Le propriétaire de ce SIRET s'oppose à la diffusion de ses données au public"
        )
        setError('siret', { message: error.message })
      }
    }
  }

  const unHumanizeSiretOnChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      if (
        watch('siret').length === 0 ||
        e.target.value.replace(/(\d|\s)*/, '').length > 0 ||
        e.target.value.length === 14
      ) {
        setValue('siret', unhumanizeSiret(e.target.value))
      }
    },
    [watch, setValue]
  )

  return (
    <FormLayout>
      <form onSubmit={handleSubmit(onSubmit)} data-testid="signup-offerer-form">
        <FormLayout.Section accessibleLabel="SIRET">
          <FormLayout.Row mdSpaceAfter>
            <TextInput
              {...register('siret')}
              label="Numéro de SIRET"
              type="text"
              required
              requiredIndicator="explicit"
              error={errors.siret?.message}
              onChange={unHumanizeSiretOnChange}
            />
          </FormLayout.Row>
          <FormLayout.Row>
            <p>
              Vous ne connaissez pas votre SIRET ?{' '}
              <Link
                color={LinkColor.NEUTRAL}
                size={LinkSize.SMALL}
                to="https://annuaire-entreprises.data.gouv.fr/"
                isExternalLink
                shouldOpenNewTab
                onClick={() => logEvent(Events.CLICKED_UNKNOWN_SIRET)}
                label="Consultez l'Annuaire des Entreprises"
              />
            </p>
          </FormLayout.Row>
        </FormLayout.Section>
        {showInvisibleBanner && <BannerInvisibleSiren />}
        <Banner
          title="Vous êtes un équipement d’une collectivité ou d’un établissement public ?"
          actions={[
            {
              href: 'https://aide.passculture.app/hc/fr/articles/4633420022300--Acteurs-Culturels-Collectivit%C3%A9-Lieu-rattach%C3%A9-%C3%A0-une-collectivit%C3%A9-S-inscrire-et-param%C3%A9trer-son-compte-pass-Culture-',
              label: 'En savoir plus',
              isExternal: true,
              type: 'link',
              icon: fullLinkIcon,
              iconAlt: 'Nouvelle fenêtre',
            },
          ]}
          description={
            <p>
              Renseignez le SIRET de la structure à laquelle vous êtes rattaché.
            </p>
          }
        />
        {submitElement(isSubmitting)}
      </form>
    </FormLayout>
  )
}
