import { useFormContext } from 'react-hook-form'

import { api } from '@/apiClient/api'
import {
  CollectiveOfferAllowedAction,
  type CollectiveOfferInstitutionModel,
  type GetCollectiveOfferResponseModel,
} from '@/apiClient/v1'
import { formatInstitutionDisplayName } from '@/commons/core/OfferEducational/utils/extractInitialInstitutionValues'
import { GET_DATA_ERROR_MESSAGE } from '@/commons/core/shared/constants'
import type { SelectOption } from '@/commons/custom_types/form'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import { isActionAllowedOnCollectiveOffer } from '@/commons/utils/isActionAllowedOnCollectiveOffer'
import { ApiSelect } from '@/ui-kit/form/ApiSelect/ApiSelect'

import type { InstitutionFormValues } from '../../commons/validationSchema'
import type { InstitutionOption } from './CollectiveOfferInstitution'

const MAX_DISPLAYED_INSTITUTIONS = 50

const showApiOptions = (options: SelectOption[]) => options

export const toInstitutionOption = (
  institution: CollectiveOfferInstitutionModel
): InstitutionOption => ({
  label: formatInstitutionDisplayName(institution),
  value: String(institution.id),
  institutionId: institution.institutionId,
})

type EducationnalInstitutionFieldProps = {
  offer: GetCollectiveOfferResponseModel
  selectedInstitution: InstitutionOption | undefined
  onSelectInstitution: (institution: InstitutionOption | undefined) => void
}

export function EducationnalInstitutionField({
  offer,
  selectedInstitution,
  onSelectInstitution,
}: Readonly<EducationnalInstitutionFieldProps>) {
  const snackBar = useSnackBar()
  const {
    setValue,
    formState: { errors },
  } = useFormContext<InstitutionFormValues>()

  const canEditInstitution = isActionAllowedOnCollectiveOffer(
    offer,
    CollectiveOfferAllowedAction.CAN_EDIT_INSTITUTION
  )

  return (
    <ApiSelect<InstitutionOption>
      name="institution"
      label="Nom de l’établissement scolaire ou code UAI"
      description="Ex : Lycee General Simone Weil ou 010456E ou Le Havre"
      minSearchLength={1}
      value={selectedInstitution?.label ?? ''}
      onSelect={(institution) => {
        onSelectInstitution(institution)
        setValue('educationalInstitution', institution?.value ?? '', {
          shouldDirty: true,
          shouldValidate: true,
        })
        setValue('teacherEmail', '')
        setValue('teacherName', '')
      }}
      onReset={() => {
        onSelectInstitution(undefined)
        setValue('educationalInstitution', '', {
          shouldDirty: true,
          shouldValidate: true,
        })
        setValue('teacherEmail', '')
        setValue('teacherName', '')
      }}
      searchApi={async (searchText) => {
        const request = await api.getEducationalInstitutions({
          query: {
            page: 1,
            q: searchText.trim(),
            perPageLimit: MAX_DISPLAYED_INSTITUTIONS,
          },
        })
        return request.educationalInstitutions.map(toInstitutionOption)
      }}
      onSearchError={() => snackBar.error(GET_DATA_ERROR_MESSAGE)}
      searchInOptions={showApiOptions}
      disabled={!canEditInstitution}
      error={errors.educationalInstitution?.message}
      required
      requiredIndicator="explicit"
    />
  )
}
