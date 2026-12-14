import { useFormContext } from 'react-hook-form'
import useSWR from 'swr'

import { api } from '@/apiClient/api'
import { isErrorAPIError } from '@/apiClient/helpers'
import type { EducationalRedactor } from '@/apiClient/v1'
import { GET_AUTOCOMPLETE_EDUCATIONAL_REDACTORS_FOR_UAI_KEY } from '@/commons/config/swrQueryKeys'
import { GET_DATA_ERROR_MESSAGE } from '@/commons/core/shared/constants'
import type { SelectOption } from '@/commons/custom_types/form'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import { ApiSelect } from '@/ui-kit/form/ApiSelect/ApiSelect'

import type { InstitutionFormValues } from '../../commons/validationSchema'

type TeacherOption = SelectOption & { email: string }

const showApiOptions = (options: SelectOption[]) => options

type TeacherFieldProps = {
  institutionUai?: string
  canEditInstitution: boolean
}

export function TeacherField({
  institutionUai,
  canEditInstitution,
}: Readonly<TeacherFieldProps>) {
  const snackBar = useSnackBar()
  const {
    setValue,
    watch,
    formState: { errors },
  } = useFormContext<InstitutionFormValues>()

  const { isLoading: isPreloadingRedactors } = useSWR(
    () =>
      canEditInstitution && institutionUai
        ? [GET_AUTOCOMPLETE_EDUCATIONAL_REDACTORS_FOR_UAI_KEY, institutionUai]
        : null,
    async ([, uai]) => {
      try {
        await api.getAutocompleteEducationalRedactorsForUai({
          query: { uai, candidate: 'preload' },
        })
      } catch (error) {
        if (isErrorAPIError(error) && error.status === 404) {
          console.warn('No redactors found')
        } else {
          snackBar.error(GET_DATA_ERROR_MESSAGE)
        }
      }
    }
  )

  const clearTeacher = () => {
    setValue('teacherEmail', '', { shouldDirty: true, shouldValidate: true })
    setValue('teacherName', '', { shouldDirty: true })
  }

  return (
    <ApiSelect<TeacherOption>
      searchContext={institutionUai}
      name="teacherEmail"
      label="Prénom et nom de l’enseignant"
      description="Saisissez au moins 3 lettres du nom pour activer la recherche. Seuls les enseignants déclarés comme rédacteurs de projet dans cet établissement sur ADAGE se trouvent dans cette liste."
      required={false}
      disabled={!canEditInstitution || !institutionUai || isPreloadingRedactors}
      value={watch('teacherName') ?? ''}
      error={errors.teacherEmail?.message}
      shouldResetOnOpen
      searchOnMount={false}
      searchOnBlur={false}
      onSearch={(searchText) => {
        if (searchText) {
          clearTeacher()
        }
      }}
      onReset={clearTeacher}
      onSelect={(teacher) => {
        setValue('teacherEmail', teacher?.email ?? '', {
          shouldDirty: true,
          shouldValidate: true,
        })
        setValue('teacherName', teacher?.label ?? '', { shouldDirty: true })
      }}
      searchApi={async (searchText) => {
        if (!institutionUai) {
          throw new Error('Cannot search teachers without an institution UAI')
        }
        const teachers = await api.getAutocompleteEducationalRedactorsForUai({
          query: { uai: institutionUai, candidate: searchText.trim() },
        })
        return teachers.map(
          ({ name, surname, email }: EducationalRedactor): TeacherOption => ({
            label: `${surname ?? ''} ${name}`.trim(),
            value: email,
            email,
          })
        )
      }}
      onSearchError={() => snackBar.error(GET_DATA_ERROR_MESSAGE)}
      searchInOptions={showApiOptions}
    />
  )
}
