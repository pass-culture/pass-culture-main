import useSWR from 'swr'

import { api } from '@/apiClient/api'
import { isErrorAPIError } from '@/apiClient/helpers'
import {
  type EligibilityDocument,
  Target,
  TargetAudience,
} from '@/apiClient/v1'
import { GET_NFD_QUERY_KEY } from '@/commons/config/swrQueryKeys'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import { objectEntries } from '@/commons/utils/object'
import { Spinner } from '@/ui-kit/Spinner/Spinner'

import {
  DEFAULT_ACTIVITY_VALUES,
  DEFAULT_OFFERER_FORM_VALUES,
} from '../constants'
import commonStyles from '../SignupJourney.module.scss'
import { useSignupJourneyContext } from '../SignupJourneyContext'
import { DocumentsForm } from './DocumentsForm'

function targetAudiencesToTargets(targets?: Target | null): TargetAudience[] {
  if (targets === Target.INDIVIDUAL_AND_EDUCATIONAL) {
    return [TargetAudience.INDIVIDUAL, TargetAudience.COLLECTIVE]
  }
  if (targets === Target.INDIVIDUAL) {
    return [TargetAudience.INDIVIDUAL]
  }
  if (targets === Target.EDUCATIONAL) {
    return [TargetAudience.COLLECTIVE]
  }
  return []
}

export const Documents = (): JSX.Element => {
  const snackBar = useSnackBar()
  const {
    addFiles,
    documentsPayload,
    activity: activityFromContext,
    offerer: offererFromContext,
  } = useSignupJourneyContext()
  const activity = activityFromContext ?? DEFAULT_ACTIVITY_VALUES
  const offerer = offererFromContext ?? DEFAULT_OFFERER_FORM_VALUES

  const {
    data: { eligibilityDocuments },
    isLoading,
  } = useSWR(
    [
      GET_NFD_QUERY_KEY,
      activity?.activity,
      offerer?.isOpenToPublic === 'true',
      offerer?.siret,
      targetAudiencesToTargets(activity?.targetCustomer),
    ],
    async ([, activity, isOpenToPublic, siret, targets]) =>
      activity && siret
        ? await api.simulateSignup({
            body: { activity, isOpenToPublic, siret, targets },
          })
        : { eligibilityDocuments: [] },
    { fallbackData: { eligibilityDocuments: [] } }
  )

  if (isLoading) {
    return <Spinner />
  }

  const onSubmit = async (docs: Record<EligibilityDocument, File[]>) => {
    try {
      objectEntries(docs).forEach(([document, files]) => {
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
        throw error
      } else if (error instanceof Error) {
        return snackBar.error(error.message)
      } else {
        return snackBar.error('Erreur lors de la sauveguarde des documents')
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

      <DocumentsForm
        onSubmit={onSubmit}
        mandatoryEligibilityDocuments={eligibilityDocuments}
      />
    </>
  )
}

// Lazy-loaded by react-router
// ts-unused-exports:disable-next-line
export const Component = Documents
