import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect, useRef, useState } from 'react'
import { FormProvider, useForm } from 'react-hook-form'
import { useLocation, useNavigate } from 'react-router'
import useSWR, { mutate } from 'swr'

import { api } from '@/apiClient/api'
import { isErrorAPIError, serializeApiErrors } from '@/apiClient/helpers'
import { FieldEnum, NatureEnum } from '@/apiClient/v1'
import { useAnalytics } from '@/app/App/analytics/firebase'
import {
  GET_OFFER_QUERY_KEY,
  GET_STOCKS_QUERY_KEY,
} from '@/commons/config/swrQueryKeys'
import { useIndividualOfferContext } from '@/commons/context/IndividualOfferContext/IndividualOfferContext'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import {
  INDIVIDUAL_OFFER_WIZARD_STEP_IDS,
  OFFER_WIZARD_MODE,
} from '@/commons/core/Offers/constants'
import { getIndividualOfferUrl } from '@/commons/core/Offers/utils/getIndividualOfferUrl'
import { isOfferDisabled } from '@/commons/core/Offers/utils/isOfferDisabled'
import {
  HasCapability,
  OfferCapabilityProvider,
} from '@/commons/core/Offers/utils/offerCapabilityContext/offerCapabilityContext'
import { PATCH_SUCCESS_MESSAGE } from '@/commons/core/shared/constants'
import { assertOrFrontendError } from '@/commons/errors/assertOrFrontendError'
import { useAppSelector } from '@/commons/hooks/useAppSelector'
import { useFormNavigationGuard } from '@/commons/hooks/useFormNavigationGuard/useFormNavigationGuard'
import { useIsCaledonian } from '@/commons/hooks/useIsCaledonian'
import { useOfferWizardMode } from '@/commons/hooks/useOfferWizardMode'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import {
  ensureCurrentUser,
  ensureSelectedPartnerVenue,
} from '@/commons/store/user/selectors'
import { toNumberOrNull } from '@/commons/utils/toNumberOrNull'
import { withVenueHelpers } from '@/commons/utils/withVenueHelpers'
import { ActionsBarSticky } from '@/components/ActionsBarSticky/ActionsBarSticky'
import { FormLayout } from '@/components/FormLayout/FormLayout'
import { Banner, BannerVariants } from '@/design-system/Banner/Banner'
import { Button } from '@/design-system/Button/Button'
import {
  ButtonColor,
  ButtonVariant,
  IconPositionEnum,
} from '@/design-system/Button/types'
import { Checkbox } from '@/design-system/Checkbox/Checkbox'
import { RadioButtonGroup } from '@/design-system/RadioButtonGroup/RadioButtonGroup'
import { TextInput } from '@/design-system/TextInput/TextInput'
import strokeLeftIcon from '@/icons/stroke-left.svg'
import strokeRightIcon from '@/icons/stroke-right.svg'
import { getAfterSubmitPath } from '@/pages/IndividualOffer/commons/utils/getAfterSubmitPath'
import { ActionBar } from '@/pages/IndividualOffer/components/ActionBar/ActionBar'
import { PhysicalLocationSubform } from '@/pages/IndividualOffer/IndividualOfferLocation/components/LocationForm/PhysicalLocationSubform/PhysicalLocationSubform'
import { FAILED_PATCH_OFFER_USER_MESSAGE } from '@/pages/IndividualOffer/IndividualOfferPriceTable/commons/constants'
import {
  disableAllFields,
  disableAllFieldsButQuantity,
  isOfferAllocineSynchronized,
  offerDisabledOrSynchro,
} from '@/pages/IndividualOfferV2/commons/utils/offerSynchroStatus'
import { DatePicker } from '@/ui-kit/form/DatePicker/DatePicker'
import { PriceInput } from '@/ui-kit/form/PriceInput/PriceInput'
import { QuantityInput } from '@/ui-kit/form/QuantityInput/QuantityInput'
import { TextArea } from '@/ui-kit/form/TextArea/TextArea'

import styles from './IndividualOfferV2TarifModalites.module.scss'
import { serializeOffer, serializeStocks } from './utils/serializers'
import { getInitialValues } from './utils/utils'
import {
  getValidationError,
  getValidationSchema,
  type TarifModalitesFormInputValues,
  type TarifModalitesFormValues,
} from './utils/validationSchema'

const IndividualOfferV2TarifModalites = () => {
  const { offer } = useIndividualOfferContext()
  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)
  const currentUser = useAppSelector(ensureCurrentUser)
  const mode = useOfferWizardMode()
  const isCaledonian = useIsCaledonian()
  const snackBar = useSnackBar()
  const hasSavedOfferRef = useRef(false)
  const { logEvent } = useAnalytics()
  const isClosed = withVenueHelpers(selectedPartnerVenue).isClosed
  const { hasPublishedOfferWithSameEan } = useIndividualOfferContext()

  const getStocksQuery = useSWR(
    offer ? [GET_STOCKS_QUERY_KEY, offer.id] : null,
    ([, offerId]) => api.getStocks({ path: { offer_id: offerId } })
  )
  const initialValues = offer
    ? getInitialValues({
        offer,
        venue: selectedPartnerVenue,
        stocks: getStocksQuery.data,
      })
    : undefined
  const [isNotify, setIsNotify] = useState(Boolean(initialValues?.bookingEmail))

  const navigate = useNavigate()
  const { pathname } = useLocation()
  const isOnboarding = pathname.includes('onboarding')
  const handlePreviousStep = () => {
    void navigate(
      getIndividualOfferUrl({
        offerId: offer?.id,
        step: INDIVIDUAL_OFFER_WIZARD_STEP_IDS.DESCRIPTION_V2,
        mode: OFFER_WIZARD_MODE.CREATION,
        isOnboarding,
      })
    )
  }

  const form = useForm<
    TarifModalitesFormInputValues,
    unknown,
    TarifModalitesFormValues
  >({
    defaultValues: initialValues,
    mode: 'onBlur',
    resolver: zodResolver(
      getValidationSchema(offer?.mandatoryFields, {
        isCaledonian: Boolean(isCaledonian),
        mode,
        bookingsQuantity: getStocksQuery.data?.stocks[0]?.bookingsQuantity ?? 0,
        isThing: offer?.nature === NatureEnum.BIEN,
      }),
      { error: getValidationError }
    ),
  })

  useEffect(() => {
    if (!offer || !getStocksQuery.data) {
      return
    }

    const values = getInitialValues({
      offer,
      venue: selectedPartnerVenue,
      stocks: getStocksQuery.data,
    })

    form.reset(values, { keepDirtyValues: true })
    setIsNotify(Boolean(values.bookingEmail))
  }, [form.reset, getStocksQuery.data, offer, selectedPartnerVenue])

  const bookingLimitDatetimeField = form.register('bookingLimitDatetime')
  const hasBookingLimit = form.watch('hasBookingLimit')

  const onSubmit = async (
    formValues: TarifModalitesFormValues
  ): Promise<boolean> => {
    assertOrFrontendError(
      offer,
      'Offer is missing when submitting "Tarifs et modalités" step.'
    )

    const hasExistingStock = Boolean(getStocksQuery.data?.stocks.length)
    const hasChanges =
      form.formState.isDirty ||
      isNotify !== Boolean(initialValues?.bookingEmail) ||
      hasBookingLimit !== Boolean(initialValues?.bookingLimitDatetime)

    try {
      await mutate(
        [GET_OFFER_QUERY_KEY, offer.id],
        api.patchOffer({
          path: { offer_id: offer.id },
          body: serializeOffer(offer, formValues, isNotify),
        }),
        { revalidate: false }
      )

      await mutate(
        [GET_STOCKS_QUERY_KEY, offer.id],
        api.upsertOfferStocks({
          path: { offer_id: offer.id },
          body: serializeStocks(
            formValues,
            offer.id,
            formValues.hasBookingLimit,
            selectedPartnerVenue.isCaledonian
          ),
        }),
        { revalidate: false }
      )

      hasSavedOfferRef.current = hasExistingStock && hasChanges

      return true
    } catch (error) {
      if (isErrorAPIError(error)) {
        const errors = Object.fromEntries(
          Object.entries(error.body).map(([field, messages]) => [
            field
              .replace(/^priceCategories\.0\./, '')
              .replace(/^stocks\.0\./, ''),
            messages,
          ])
        )
        serializeApiErrors(errors, form.setError)
      }
      snackBar.error(FAILED_PATCH_OFFER_USER_MESSAGE)
      return false
    }
  }

  const afterSubmitPath = () =>
    getAfterSubmitPath({
      offerId: offer?.id,
      mode,
      isOnboarding,
      followingStep: INDIVIDUAL_OFFER_WIZARD_STEP_IDS.SUMMARY_V2,
    })
  const afterSubmitState = () =>
    hasSavedOfferRef.current
      ? { successMessage: 'Votre offre a bien été modifiée.' }
      : undefined

  const { navigationGuardedSubmitHandler, navigationGuardDialog } =
    useFormNavigationGuard({
      afterSubmitPath,
      afterSubmitState,
      form,
      onSubmit,
      saveAndLeaveSuccessMessage: PATCH_SUCCESS_MESSAGE,
    })

  if (!offer) {
    return
  }

  const isOfferDisabledOrSynchronized = offerDisabledOrSynchro(offer, isClosed)
  const areAllFieldsDisabled = disableAllFields(
    offer,
    hasPublishedOfferWithSameEan,
    isClosed
  )
  const areAllFieldsDisabledButQuantity = disableAllFieldsButQuantity(
    offer,
    areAllFieldsDisabled
  )

  return (
    <OfferCapabilityProvider capabilities={offer.capabilities}>
      <FormProvider {...form}>
        <form onSubmit={navigationGuardedSubmitHandler}>
          <FormLayout>
            <FormLayout.MandatoryInfo />
            <FormLayout.Section title="Tarifs et stocks">
              <FormLayout.Row inline mdSpaceAfter>
                <HasCapability name={FieldEnum.PRICE}>
                  <PriceInput
                    {...form.register('price', {
                      valueAsNumber: true,
                    })}
                    value={form.watch('price')}
                    disabled={
                      areAllFieldsDisabled || areAllFieldsDisabledButQuantity
                    }
                    error={form.formState.errors.price?.message}
                    label="Prix"
                    currency={isCaledonian ? 'XPF' : 'EUR'}
                    showFreeCheckbox={false}
                    required={offer.mandatoryFields.includes(FieldEnum.PRICE)}
                  />
                </HasCapability>
                <HasCapability name={FieldEnum.STOCK}>
                  <QuantityInput
                    disabled={areAllFieldsDisabled}
                    error={form.formState.errors?.quantity?.message}
                    label="Stock"
                    min={
                      mode === OFFER_WIZARD_MODE.CREATION
                        ? 1
                        : (getStocksQuery.data?.stocks[0]?.bookingsQuantity ??
                          0)
                    }
                    onChange={(e) =>
                      form.setValue(
                        'quantity',
                        toNumberOrNull(e.target.value),
                        {
                          shouldDirty: true,
                          shouldValidate: e.target.value === '',
                        }
                      )
                    }
                    value={form.watch('quantity')}
                    onBlur={() => void form.trigger('quantity')}
                    required={offer.mandatoryFields.includes(FieldEnum.STOCK)}
                  />
                </HasCapability>
              </FormLayout.Row>
            </FormLayout.Section>

            <HasCapability name={FieldEnum.LOCATION}>
              <FormLayout.Section title="Où récupérer l’offre">
                <PhysicalLocationSubform isDisabled={false} />
                {mode === OFFER_WIZARD_MODE.EDITION && (
                  <Banner title="Les modalités d’accessibilité de votre structure sont visibles sur votre offre sur l’application. Si vous souhaitez les modifier, vous pouvez le faire dans votre l’onglet “Page sur l’app”." />
                )}
              </FormLayout.Section>
            </HasCapability>
            <FormLayout.Section title="Informations pratiques">
              <HasCapability name={FieldEnum.BOOKING_LIMIT}>
                <FormLayout.Row mdSpaceAfter>
                  <RadioButtonGroup
                    label="Votre offre a-t-elle une date limite de réservation ? *"
                    name="hasBookingLimit"
                    variant="detailed"
                    display="horizontal"
                    disabled={
                      areAllFieldsDisabled || areAllFieldsDisabledButQuantity
                    }
                    sizing="hug"
                    options={[
                      {
                        label: 'Oui',
                        value: 'yes',
                      },
                      {
                        label: 'Non',
                        value: 'no',
                      },
                    ]}
                    checkedOption={hasBookingLimit ? 'yes' : 'no'}
                    onChange={(e) =>
                      form.setValue(
                        'hasBookingLimit',
                        e.target.value === 'yes',
                        {
                          shouldDirty: true,
                        }
                      )
                    }
                  />
                </FormLayout.Row>

                {hasBookingLimit && (
                  <FormLayout.Row mdSpaceAfter>
                    <DatePicker
                      {...bookingLimitDatetimeField}
                      label="Dernier jour pour réserver"
                      minDate={new Date()}
                      required
                      subTitle="Ce jour est inclus."
                      error={
                        form.formState.errors.bookingLimitDatetime?.message
                      }
                      onBlur={(event) => {
                        void bookingLimitDatetimeField.onBlur(event)
                        const bookingLimitDatetime = form.getValues(
                          'bookingLimitDatetime'
                        )
                        if (
                          form.formState.defaultValues?.bookingLimitDatetime !==
                          bookingLimitDatetime
                        ) {
                          logEvent(Events.UPDATED_BOOKING_LIMIT_DATE, {
                            bookingLimitDatetime: bookingLimitDatetime || '',
                          })
                        }
                      }}
                      pickerClassName={styles['booking-limit']}
                    />
                  </FormLayout.Row>
                )}
              </HasCapability>
              <HasCapability name={FieldEnum.COMPLEMENTARY_INFO}>
                <FormLayout.Row mdSpaceAfter>
                  <TextArea
                    {...form.register('withdrawalDetails')}
                    label="Informations complémentaires à communiquer aux jeunes après qu’ils aient effectué une réservation "
                    maxLength={500}
                    disabled={
                      isOfferDisabledOrSynchronized &&
                      !isOfferAllocineSynchronized(offer)
                    }
                    required={offer.mandatoryFields.includes(
                      FieldEnum.COMPLEMENTARY_INFO
                    )}
                  />
                </FormLayout.Row>
              </HasCapability>
              <HasCapability name={FieldEnum.VALIDATION_POLICY_BIEN}>
                <Banner
                  variant={BannerVariants.WARNING}
                  title="Validation obligatoire"
                  description="Sans validation de la contremarque, la réservation sera annulée et remise en vente après 30 jours. Vous ne serez pas remboursé."
                />
              </HasCapability>
              <HasCapability name={FieldEnum.VALIDATION_POLICY_BOOK}>
                <Banner
                  variant={BannerVariants.WARNING}
                  title="Validation obligatoire"
                  description="Sans validation de la contremarque, la réservation sera annulée et remise en vente après 10 jours. Vous ne serez pas remboursé."
                />
              </HasCapability>
            </FormLayout.Section>
            <HasCapability name={FieldEnum.NO_CREDIT_LINK}>
              <FormLayout.Section
                title="Lien de réservation externe en l’absence de crédit"
                description="S’ils ne disposent pas ou plus de crédit, les utilisateurs de
                      l’application seront redirigés sur ce lien pour pouvoir néanmoins
                      profiter de votre offre."
              >
                <FormLayout.Row mdSpaceAfter>
                  <TextInput
                    {...form.register('externalTicketOfficeUrl')}
                    label="URL de votre site ou billetterie"
                    type="url"
                    disabled={isOfferDisabled(offer) || isClosed}
                    description="Format : https://exemple.com"
                    error={
                      form.formState.errors.externalTicketOfficeUrl?.message
                    }
                    required={offer.mandatoryFields.includes(
                      FieldEnum.NO_CREDIT_LINK
                    )}
                  />
                </FormLayout.Row>
              </FormLayout.Section>
            </HasCapability>
            <HasCapability name={FieldEnum.EMAIL_NOTIFICATION}>
              <FormLayout.Section title="Notifications">
                <FormLayout.Row mdSpaceAfter>
                  <Checkbox
                    label="Être notifié par email des réservations"
                    checked={isNotify}
                    disabled={isOfferDisabledOrSynchronized}
                    onChange={(e) => {
                      if (e.target.checked && !form.watch('bookingEmail')) {
                        form.setValue(
                          'bookingEmail',
                          offer?.venue.bookingEmail ?? currentUser.email,
                          { shouldDirty: true }
                        )
                      }

                      setIsNotify(e.target.checked)
                    }}
                  />
                </FormLayout.Row>
                {isNotify && (
                  <FormLayout.Row mdSpaceAfter>
                    <TextInput
                      {...form.register('bookingEmail')}
                      type="email"
                      label="Email auquel envoyer les notifications"
                      maxCharactersCount={90}
                      disabled={isOfferDisabledOrSynchronized}
                      description="Format : email@exemple.com"
                      required
                      requiredIndicator="explicit"
                      error={form.formState.errors.bookingEmail?.message}
                    />
                  </FormLayout.Row>
                )}
              </FormLayout.Section>
            </HasCapability>
          </FormLayout>
          {mode === OFFER_WIZARD_MODE.EDITION ? (
            <ActionBar
              isEmbedded
              isDisabled={
                form.formState.isSubmitting ||
                (!form.formState.isDirty &&
                  isNotify === Boolean(initialValues?.bookingEmail))
              }
              step={INDIVIDUAL_OFFER_WIZARD_STEP_IDS.TARIFS_V2}
            />
          ) : (
            <ActionsBarSticky hasSideNav={false} isEmbedded>
              <ActionsBarSticky.Left>
                <Button
                  color={ButtonColor.NEUTRAL}
                  variant={ButtonVariant.SECONDARY}
                  onClick={handlePreviousStep}
                  label="Étape précédente"
                  icon={strokeLeftIcon}
                  iconPosition={IconPositionEnum.LEFT}
                />
              </ActionsBarSticky.Left>
              <ActionsBarSticky.Right>
                <Button
                  type="submit"
                  color={ButtonColor.BRAND}
                  variant={ButtonVariant.PRIMARY}
                  label="Enregistrer et continuer"
                  icon={strokeRightIcon}
                  iconPosition={IconPositionEnum.RIGHT}
                />
              </ActionsBarSticky.Right>
            </ActionsBarSticky>
          )}
          {navigationGuardDialog}
        </form>
      </FormProvider>
    </OfferCapabilityProvider>
  )
}

// ts-unused-exports:disable-next-line
export const Component = IndividualOfferV2TarifModalites
