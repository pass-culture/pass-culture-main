import { zodResolver } from '@hookform/resolvers/zod'
import { Controller, type SubmitHandler, useForm } from 'react-hook-form'
import z from 'zod'

import { isErrorAPIError, serializeApiErrors } from '@/apiClient/helpers'
import { EligibilityDocument } from '@/apiClient/v1'
import { useAnalytics } from '@/app/App/analytics/firebase'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import { SIGNUP_STEP_IDS } from '@/components/SignupStepper/constants'
import { Button } from '@/design-system/Button/Button'
import { ButtonVariant } from '@/design-system/Button/types'
import { FilesUpload } from '@/design-system/FilesUpload/FilesUpload'

import commonStyles from '../SignupJourney.module.scss'
import { useSignupJourneyContext } from '../SignupJourneyContext'

type DocumentsFormProps = {
  mandatoryEligibilityDocuments: EligibilityDocument[]
  onSubmit: (docs: Record<EligibilityDocument, File[]>) => Promise<void>
}

// TODO(mdesquilbet): ticket PC-44638
const buildSchema = (_mandatoryEligibilityDocuments: EligibilityDocument[]) => {
  return z.object({
    [EligibilityDocument.CRIMINAL_RECORDS]: z.array(z.file()).length(1),
    [EligibilityDocument.DIPLOMAS]: z.array(z.file()).nonempty(),
    [EligibilityDocument.SHOP_PICTURES]: z.array(z.file()).nonempty(),
  })
}
type FormValues = z.infer<ReturnType<typeof buildSchema>>

export const DocumentsForm = ({
  mandatoryEligibilityDocuments,
  onSubmit,
}: Readonly<DocumentsFormProps>): JSX.Element => {
  const { logEvent } = useAnalytics()
  const { setDocument } = useSignupJourneyContext()

  const {
    handleSubmit,
    control,
    setError,
    formState: { isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(buildSchema(mandatoryEligibilityDocuments)),
  })

  const doSubmit: SubmitHandler<FormValues> = async (data) => {
    try {
      return await onSubmit(data as Record<EligibilityDocument, File[]>)
    } catch (error) {
      if (isErrorAPIError(error)) {
        serializeApiErrors(error.body, setError)
      }
    }
  }

  return (
    <form onSubmit={handleSubmit(doSubmit)}>
      <Controller
        control={control}
        name={EligibilityDocument.DIPLOMAS}
        render={({ field, fieldState }) => (
          <FilesUpload
            {...field}
            onChange={(files: File[]) => {
              setDocument(EligibilityDocument.DIPLOMAS, files)
              return field.onChange(files)
            }}
            label="Diplomas"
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
            onChange={(files: File[]) => {
              setDocument(EligibilityDocument.CRIMINAL_RECORDS, files)
              return field.onChange(files)
            }}
            label="Criminal records"
            description="Pour expliquer ce que vous souhaitez proposer"
            error={fieldState.error?.message}
            accept={{ 'application/pdf': ['.pdf'] }}
            maxSize={5_000_000}
            maxFiles={1}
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
            onChange={(files: File[]) => {
              setDocument(EligibilityDocument.SHOP_PICTURES, files)
              return field.onChange(files)
            }}
            label="Shop pictures"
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
  )
}
