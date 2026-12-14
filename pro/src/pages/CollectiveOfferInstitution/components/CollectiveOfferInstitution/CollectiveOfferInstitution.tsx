import { yupResolver } from '@hookform/resolvers/yup'
import { useEffect, useRef, useState } from 'react'
import { FormProvider, useForm } from 'react-hook-form'
import useSWR, { useSWRConfig } from 'swr'
import { useDebouncedCallback } from 'use-debounce'

import { api } from '@/apiClient/api'
import { isErrorAPIError, serializeApiErrors } from '@/apiClient/helpers'
import {
  CollectiveOfferAllowedAction,
  type EducationalRedactor,
  type GetCollectiveOfferResponseModel,
  type PatchCollectiveOfferEducationalInstitution,
} from '@/apiClient/v1'
import {
  GET_AUTOCOMPLETE_EDUCATIONAL_REDACTORS_FOR_UAI_KEY,
  GET_COLLECTIVE_OFFER_QUERY_KEY,
  GET_COLLECTIVE_REQUEST_INFORMATIONS_QUERY_KEY,
} from '@/commons/config/swrQueryKeys'
import { isCollectiveOffer, Mode } from '@/commons/core/OfferEducational/types'
import { computeURLCollectiveOfferId } from '@/commons/core/OfferEducational/utils/computeURLCollectiveOfferId'
import { extractInitialInstitutionValues } from '@/commons/core/OfferEducational/utils/extractInitialInstitutionValues'
import {
  GET_DATA_ERROR_MESSAGE,
  SENT_DATA_ERROR_MESSAGE,
} from '@/commons/core/shared/constants'
import type { SelectOption } from '@/commons/custom_types/form'
import { useAppSelector } from '@/commons/hooks/useAppSelector'
import { useFormNavigationGuard } from '@/commons/hooks/useFormNavigationGuard/useFormNavigationGuard'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import { ensureSelectedPartnerVenue } from '@/commons/store/user/selectors'
import { isActionAllowedOnCollectiveOffer } from '@/commons/utils/isActionAllowedOnCollectiveOffer'
import { withVenueHelpers } from '@/commons/utils/withVenueHelpers'
import { ActionsBarSticky } from '@/components/ActionsBarSticky/ActionsBarSticky'
import { BannerPublicApi } from '@/components/BannerPublicApi/BannerPublicApi'
import { FormLayout } from '@/components/FormLayout/FormLayout'
import { OfferEducationalActions } from '@/components/OfferEducationalActions/OfferEducationalActions'
import { Banner, BannerVariants } from '@/design-system/Banner/Banner'
import { Button } from '@/design-system/Button/Button'
import { ButtonColor, ButtonVariant } from '@/design-system/Button/types'
import { SelectAutocomplete } from '@/ui-kit/form/SelectAutoComplete/SelectAutocomplete'
import { Spinner } from '@/ui-kit/Spinner/Spinner'

import { INSTITUTION_GENERIC_ERROR_MESSAGE } from '../../commons/constants'
import {
  type InstitutionFormValues,
  validationSchema,
} from '../../commons/validationSchema'
import styles from './CollectiveOfferInstitution.module.scss'
import {
  EducationnalInstitutionField,
  toInstitutionOption,
} from './EducationnalInstitutionField'

export interface CollectiveOfferInstitutionProps {
  mode: Mode
  initialValues: InstitutionFormValues
  offer: GetCollectiveOfferResponseModel
  requestId?: string | null
}
export type InstitutionOption = SelectOption & {
  institutionId: string
}

interface TeacherOption extends SelectOption {
  surname: string | null
  name: string
  email: string
}

export const CollectiveOfferInstitutionScreen = ({
  mode,
  initialValues,
  offer,
  requestId = '',
}: CollectiveOfferInstitutionProps) => {
  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)
  const isClosed = withVenueHelpers(selectedPartnerVenue).isClosed

  const snackBar = useSnackBar()
  const showError = snackBar.error
  const { mutate } = useSWRConfig()

  const [teachersOptions, setTeachersOptions] = useState<TeacherOption[]>([])
  const [selectedInstitution, setSelectedInstitution] = useState<
    InstitutionOption | undefined
  >(() =>
    offer.institution ? toInstitutionOption(offer.institution) : undefined
  )
  const initializedRequestRef = useRef<string | null>(null)
  const teacherSearchVersion = useRef(0)
  // Read by `afterSubmitState` so the success message is shown by the next
  // screen once it has taken over, instead of racing with the navigation.
  const hasSavedInstitutionRef = useRef(false)

  const canEditInstitution = isActionAllowedOnCollectiveOffer(
    offer,
    CollectiveOfferAllowedAction.CAN_EDIT_INSTITUTION
  )

  const { data: requestInformations, error: requestError } = useSWR(
    () =>
      requestId
        ? [GET_COLLECTIVE_REQUEST_INFORMATIONS_QUERY_KEY, requestId]
        : null,
    ([, id]) =>
      api.getCollectiveOfferRequest({ path: { request_id: Number(id) } })
  )

  const manualFormValidation = (
    body: PatchCollectiveOfferEducationalInstitution
  ) => {
    if (!body.educationalInstitutionId) {
      form.setError('educationalInstitution', {
        message: INSTITUTION_GENERIC_ERROR_MESSAGE,
      })
      return false
    }
    return true
  }

  const onSubmit = async (values: InstitutionFormValues): Promise<boolean> => {
    if (!form.formState.isDirty && !requestId) {
      return true
    }

    const selectedTeacher = teachersOptions.find(
      (teacher) => teacher.value === values.teacherEmail
    )
    const teacherEmail = selectedTeacher ? selectedTeacher.email : null

    const isValid = manualFormValidation({
      educationalInstitutionId: Number(values.educationalInstitution),
      teacherEmail,
    })
    if (!isValid) {
      return false
    }

    try {
      const collectiveOffer =
        await api.patchCollectiveOffersEducationalInstitution({
          path: { offer_id: offer.id },
          body: {
            educationalInstitutionId: Number(values.educationalInstitution),
            teacherEmail,
          },
        })
      await mutate(
        [GET_COLLECTIVE_OFFER_QUERY_KEY, Number(offer.id)],
        collectiveOffer,
        { revalidate: false }
      )

      reset({
        ...extractInitialInstitutionValues(collectiveOffer.institution),
      })

      hasSavedInstitutionRef.current = true

      return true
    } catch (error) {
      if (isErrorAPIError(error)) {
        serializeApiErrors(error.body, form.setError)
      } else {
        snackBar.error(SENT_DATA_ERROR_MESSAGE)
      }

      return false
    }
  }

  const form = useForm<InstitutionFormValues>({
    defaultValues: initialValues,
    resolver: yupResolver<InstitutionFormValues, unknown, unknown>(
      validationSchema
    ),
    mode: 'onBlur',
  })

  const {
    setValue,
    reset,
    watch,
    formState: { isDirty, errors },
  } = form

  const afterSubmitPath =
    mode === Mode.CREATION
      ? `/offre/${offer.id}/collectif/creation/recapitulatif`
      : `/offre/${computeURLCollectiveOfferId(
          offer.id,
          false
        )}/collectif/recapitulatif`
  const afterSubmitState = () =>
    hasSavedInstitutionRef.current
      ? {
          successMessage:
            'Les paramètres de visibilité de votre offre ont bien été enregistrés',
        }
      : undefined
  const { navigationGuardDialog, navigationGuardedSubmitHandler } =
    useFormNavigationGuard({
      afterSubmitPath,
      afterSubmitState,
      form,
      onSubmit,
    })

  const teacherEmail = watch('teacherEmail')
  const selectedTeacher = teachersOptions.find(
    (_teacher) => _teacher.value === teacherEmail
  )

  const { isLoading: isPreloadingRedactors } = useSWR(
    () =>
      canEditInstitution && selectedInstitution?.institutionId
        ? [
            GET_AUTOCOMPLETE_EDUCATIONAL_REDACTORS_FOR_UAI_KEY,
            selectedInstitution.institutionId,
          ]
        : null,
    async ([, institutionUai]) => {
      try {
        if (institutionUai) {
          await api.getAutocompleteEducationalRedactorsForUai({
            query: { uai: institutionUai, candidate: 'preload' },
          })
        }
      } catch (error) {
        if (isErrorAPIError(error) && error.status === 404) {
          console.warn('No redactors found')
        } else {
          snackBar.error(GET_DATA_ERROR_MESSAGE)
        }
      }
    }
  )

  useEffect(() => {
    if (
      !requestId ||
      !requestInformations ||
      initializedRequestRef.current === requestId
    ) {
      return
    }

    initializedRequestRef.current = requestId
    setSelectedInstitution(toInstitutionOption(requestInformations.institution))
    reset(
      extractInitialInstitutionValues(
        requestInformations.institution,
        null,
        requestInformations
      )
    )

    const { firstName, lastName, email } = requestInformations.redactor
    setTeachersOptions([
      {
        label: `${firstName ?? ''} ${lastName ?? ''}`.trim(),
        value: email,
        surname: lastName ?? '',
        name: firstName ?? '',
        email,
      },
    ])
  }, [requestId, requestInformations, reset])

  useEffect(() => {
    if (requestError) {
      showError(GET_DATA_ERROR_MESSAGE)
    }
  }, [requestError, showError])

  const onSearchTeacher = useDebouncedCallback(
    async (pattern: string, version: number) => {
      const searchTeacherValue = pattern.trim()

      if (
        !searchTeacherValue ||
        searchTeacherValue.length < 3 ||
        !selectedInstitution
      ) {
        setTeachersOptions([])
        return
      }

      try {
        const payload = await api.getAutocompleteEducationalRedactorsForUai({
          query: {
            uai: selectedInstitution.institutionId,
            candidate: searchTeacherValue,
          },
        })
        if (version !== teacherSearchVersion.current) {
          return
        }
        setTeachersOptions(
          payload.map(
            ({ name, surname, email }: EducationalRedactor): TeacherOption => ({
              label: `${surname} ${name}`.trim(),
              value: email,
              surname,
              name,
              email,
            })
          )
        )
      } catch {
        if (version === teacherSearchVersion.current) {
          showError(GET_DATA_ERROR_MESSAGE)
        }
      }
    },
    400
  )

  const requestIdQueryParam = requestId ? `?requete=${requestId}` : ''
  const previousStepPath = `/offre/${offer.id}/collectif/informations-pratiques${requestIdQueryParam}`

  if (requestId && !requestInformations && !requestError) {
    return <Spinner />
  }

  return (
    <>
      <OfferEducationalActions
        className={styles.actions}
        isReadOnly={isClosed}
        offer={offer}
        mode={mode}
      />

      <FormProvider {...form}>
        <div className={styles.container}>
          <form onSubmit={navigationGuardedSubmitHandler}>
            <FormLayout>
              {isCollectiveOffer(offer) && offer.isPublicApi && (
                <BannerPublicApi className={styles['banner-space']} />
              )}
              <FormLayout.Section
                title="Renseignez l'établissement scolaire et l'enseignant"
                description="Votre offre sera visible uniquement par l'établissement
                choisi. Vous pouvez également préciser l'enseignant."
              >
                <FormLayout.Row className={styles['row-layout']} mdSpaceAfter>
                  <EducationnalInstitutionField
                    offer={offer}
                    selectedInstitution={selectedInstitution}
                    onSelectInstitution={(institution) => {
                      ++teacherSearchVersion.current
                      setSelectedInstitution(institution)
                      setTeachersOptions([])
                    }}
                  />
                </FormLayout.Row>
                <FormLayout.Row className={styles['row-layout']} mdSpaceAfter>
                  <SelectAutocomplete
                    name="teacherEmail"
                    options={teachersOptions}
                    label="Prénom et nom de l’enseignant"
                    required={false}
                    description="Saisissez au moins 3 lettres du nom pour activer la recherche. Seuls les enseignants déclarés comme rédacteurs de projet dans cet établissement sur ADAGE se trouvent dans cette liste."
                    shouldResetOnOpen={true}
                    clearSearchOnBlur={
                      !selectedTeacher && !watch('teacherName')
                    }
                    onSearch={(searchText) => {
                      setValue('teacherEmail', '', {
                        shouldDirty: true,
                        shouldValidate: true,
                      })
                      setValue('teacherName', '', { shouldDirty: true })
                      void onSearchTeacher(
                        searchText,
                        ++teacherSearchVersion.current
                      )
                    }}
                    disabled={
                      !canEditInstitution ||
                      !watch('educationalInstitution') ||
                      isPreloadingRedactors
                    }
                    onChange={(event) => {
                      setValue('teacherEmail', event.target.value, {
                        shouldDirty: true,
                        shouldValidate: true,
                      })
                    }}
                    value={selectedTeacher?.value || watch('teacherName')}
                    error={errors.teacherEmail?.message}
                  />
                </FormLayout.Row>
                {Boolean(watch('educationalInstitution')) && (
                  <FormLayout.Row className={styles['row-layout']}>
                    <Banner
                      variant={BannerVariants.DEFAULT}
                      title="Ce champ est facultatif : sans enseignant renseigné, toutes les personnes de l'établissement scolaire peuvent voir et préréserver cette offre."
                    />
                  </FormLayout.Row>
                )}
              </FormLayout.Section>
              <ActionsBarSticky isEmbedded>
                <ActionsBarSticky.Left>
                  <Button
                    as="router-link"
                    variant={ButtonVariant.SECONDARY}
                    color={
                      mode === Mode.CREATION
                        ? ButtonColor.BRAND
                        : ButtonColor.NEUTRAL
                    }
                    to={
                      mode === Mode.CREATION
                        ? previousStepPath
                        : '/offres/collectives'
                    }
                    label={
                      mode === Mode.CREATION ? 'Retour' : 'Annuler et quitter'
                    }
                  />
                </ActionsBarSticky.Left>
                <ActionsBarSticky.Right dirtyForm={isDirty} mode={mode}>
                  <Button
                    type="submit"
                    disabled={
                      !watch('educationalInstitution') || !canEditInstitution
                    }
                    label="Enregistrer et continuer"
                  />
                </ActionsBarSticky.Right>
              </ActionsBarSticky>
            </FormLayout>
          </form>
        </div>
      </FormProvider>

      {navigationGuardDialog}
    </>
  )
}
