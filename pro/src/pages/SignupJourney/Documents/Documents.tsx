import { zodResolver } from '@hookform/resolvers/zod'
import { Controller, type SubmitHandler, useForm } from 'react-hook-form'
import z from 'zod'

import { api } from '@/apiClient/api'
import { isErrorAPIError, serializeApiErrors } from '@/apiClient/helpers'
import { EligibilityDocument } from '@/apiClient/v1'
import { useAnalytics } from '@/app/App/analytics/firebase'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import { objectEntries } from '@/commons/utils/object'
import { SIGNUP_STEP_IDS } from '@/components/SignupStepper/constants'
import { Button } from '@/design-system/Button/Button'
import { ButtonVariant } from '@/design-system/Button/types'
import { FilesUpload } from '@/design-system/FilesUpload/FilesUpload'

import commonStyles from '../SignupJourney.module.scss'
import { useSignupJourneyContext } from '../SignupJourneyContext'

const schema = z.object({
  [EligibilityDocument.CRIMINAL_RECORDS]: z.array(z.file()).length(1),
  [EligibilityDocument.DIPLOMAS]: z.array(z.file()).nonempty(),
  [EligibilityDocument.SHOP_PICTURES]: z.array(z.file()).nonempty(),
})
type FormValues = z.infer<typeof schema>

export const Documents = (): JSX.Element => {
  const { logEvent } = useAnalytics()
  const { addFiles, documentsPayload } = useSignupJourneyContext()

  const {
    handleSubmit,
    control,
    setError,
    formState: { isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) })

  const onSubmit: SubmitHandler<FormValues> = async (data) => {
    try {
      objectEntries(data).forEach(([document, files]) => {
        addFiles(Array.isArray(files) ? files : [files], document)
      })
      await api.uploadEligibiliyDocuments({
        body: {
          ...documentsPayload,
          venueId: 1,
        },
      })
    } catch (error) {
      if (isErrorAPIError(error)) {
        serializeApiErrors(error.body, setError)
      }
    }
  }

  return (
    <>
      <h1 className={commonStyles['title']}>Vos justificatifs</h1>
      <p className={commonStyles['subheading-description']}>
        Ces éléments nous permettent d’évaluer votre éligibilité au pass
        Culture. Les champs suivis d’un * sont obligatoires.
      </p>

      <form onSubmit={handleSubmit(onSubmit)}>
        <Controller
          control={control}
          name={EligibilityDocument.DIPLOMAS}
          render={({ field, fieldState }) => (
            <FilesUpload
              {...field}
              label="Une description détaillée de vos offres"
              description="Pour expliquer ce que vous souhaitez proposer"
              error={fieldState.error?.message}
              accept={{ 'application/pdf': ['.pdf'] }}
              maxSize={5_000_000}
              maxFiles={3}
              required
            />
          )}
        />

        <Controller
          control={control}
          name={EligibilityDocument.CRIMINAL_RECORDS}
          render={({ field, fieldState }) => (
            <FilesUpload
              {...field}
              label="Une description détaillée de vos offres"
              description="Pour expliquer ce que vous souhaitez proposer"
              error={fieldState.error?.message}
              accept={{ 'application/pdf': ['.pdf'] }}
              maxSize={5_000_000}
              required
            />
          )}
        />

        <Controller
          control={control}
          name={EligibilityDocument.SHOP_PICTURES}
          render={({ field, fieldState }) => (
            <FilesUpload
              {...field}
              label="Une description détaillée de vos offres"
              description="Pour expliquer ce que vous souhaitez proposer"
              error={fieldState.error?.message}
              accept={{
                'application/pdf': ['.pdf'],
                'application/image': ['.png', '.jpg', '.jpeg'],
              }}
              maxSize={5_000_000}
              maxFiles={3}
              required
            />
          )}
        />

        <div className={commonStyles['next-actions']}>
          <Button
            as="router-link"
            to="/inscription/structure/activite"
            label="Retour"
            variant={ButtonVariant.SECONDARY}
            onClick={() => {
              logEvent(Events.CLICKED_ONBOARDING_FORM_NAVIGATION, {
                from: location.pathname,
                to: SIGNUP_STEP_IDS.ACTIVITY,
                used: 'Retour',
              })
            }}
            disabled={isSubmitting}
          />
          <Button
            type="submit"
            label="Continuer"
            onClick={() => {
              logEvent(Events.CLICKED_ONBOARDING_FORM_NAVIGATION, {
                from: location.pathname,
                to: SIGNUP_STEP_IDS.VALIDATION,
                used: 'Continuer',
              })
            }}
            disabled={isSubmitting}
          />
        </div>
      </form>
    </>
  )
}

// Lazy-loaded by react-router
// ts-unused-exports:disable-next-line
export const Component = Documents
