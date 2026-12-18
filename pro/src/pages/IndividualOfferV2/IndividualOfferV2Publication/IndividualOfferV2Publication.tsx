import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { FormProvider, useForm } from 'react-hook-form'
import { useLocation, useNavigate } from 'react-router'
import useSWR, { mutate } from 'swr'

import { api } from '@/apiClient/api'
import { getHumanReadableApiError } from '@/apiClient/helpers'
import { StocksOrderedBy } from '@/apiClient/v1'
import { zPatchOfferPublishBodyModel } from '@/apiClient/zod/zod.gen'
import {
  GET_NEXT_STOCK_QUERY_KEY,
  GET_OFFER_QUERY_KEY,
} from '@/commons/config/swrQueryKeys'
import { useIndividualOfferContext } from '@/commons/context/IndividualOfferContext/IndividualOfferContext'
import {
  INDIVIDUAL_OFFER_WIZARD_STEP_IDS,
  OFFER_WIZARD_MODE,
} from '@/commons/core/Offers/constants'
import { getIndividualOfferUrl } from '@/commons/core/Offers/utils/getIndividualOfferUrl'
import { assertOrFrontendError } from '@/commons/errors/assertOrFrontendError'
import { useAppSelector } from '@/commons/hooks/useAppSelector'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import { useSyncVenueCache } from '@/commons/hooks/useSyncVenueCache'
import { ensureSelectedPartnerVenue } from '@/commons/store/user/selectors'
import { getDepartmentCode } from '@/commons/utils/getDepartmentCode'
import { serializeDateTimeToUTCFromLocalDepartment } from '@/commons/utils/timezone'
import { ActionsBarSticky } from '@/components/ActionsBarSticky/ActionsBarSticky'
import { FormLayout } from '@/components/FormLayout/FormLayout'
import { PublicationAndBookingFields } from '@/components/PublicationAndBookingFields/PublicationAndBookingFields'
import { RedirectToBankAccountDialog } from '@/components/RedirectToBankAccountDialog/RedirectToBankAccountDialog'
import { Button } from '@/design-system/Button/Button'
import {
  ButtonColor,
  ButtonVariant,
  IconPositionEnum,
} from '@/design-system/Button/types'
import strokeLeftIcon from '@/icons/stroke-left.svg'
import { TipsBanner } from '@/ui-kit/TipsBanner/TipsBanner'

import styles from './IndividualOfferV2Publication.module.scss'
import {
  getValidationSchema,
  type PublicationFormValues,
} from './validationSchema'

const IndividualOfferV2Publication = () => {
  const [displayRedirectDialog, setDisplayRedirectDialog] = useState(false)
  const { offer } = useIndividualOfferContext()
  assertOrFrontendError(offer, 'Offer must be defined for publication step')
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const isOnboarding = pathname.includes('onboarding')
  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)
  const { syncVenue } = useSyncVenueCache()
  const snackBar = useSnackBar()

  const getStocksQuery = useSWR(
    offer.id ? [GET_NEXT_STOCK_QUERY_KEY, offer.id] : null,
    ([, offerId]) =>
      api.getStocks({
        path: { offer_id: offerId },
        query: {
          stocks_limit_per_page: 1,
          page: 1,
          order_by_desc: false,
          order_by: StocksOrderedBy.BOOKING_LIMIT_DATETIME,
          only_future_stocks: true,
        },
      })
  )

  // TODO (cmoinier) using old confirmation URL for now, new page in next ticket
  const offerConfirmationStepUrl = isOnboarding
    ? '/accueil'
    : getIndividualOfferUrl({
        offerId: offer.id,
        step: INDIVIDUAL_OFFER_WIZARD_STEP_IDS.CONFIRMATION,
        mode: OFFER_WIZARD_MODE.CREATION,
        isOnboarding,
      })

  const nextBookingLimitDatetime =
    getStocksQuery.data?.stocks[0]?.bookingLimitDatetime ?? ''

  const onPublish = async (values: PublicationFormValues) => {
    const departmentCode = getDepartmentCode(offer, selectedPartnerVenue)

    try {
      const publishIndividualOfferResponse = await api.patchPublishOffer({
        body: zPatchOfferPublishBodyModel.parse({
          id: offer.id,
          publicationDatetime:
            values.publicationMode === 'later' &&
            values.publicationDate &&
            values.publicationTime
              ? serializeDateTimeToUTCFromLocalDepartment(
                  values.publicationDate,
                  values.publicationTime,
                  departmentCode
                )
              : undefined,
          bookingAllowedDatetime:
            values.bookingAllowedMode === 'later' &&
            values.bookingAllowedDate &&
            values.bookingAllowedTime
              ? serializeDateTimeToUTCFromLocalDepartment(
                  values.bookingAllowedDate,
                  values.bookingAllowedTime,
                  departmentCode
                )
              : undefined,
        }),
      })
      await mutate([GET_OFFER_QUERY_KEY, offer.id])

      // Sync venue data between SWR cache and Redux store to update the homepage
      await syncVenue(offer.venue.id)

      const shouldDisplayRedirectDialog =
        isOnboarding ||
        (publishIndividualOfferResponse.isNonFreeOffer &&
          !selectedPartnerVenue.hasNonFreeOffers &&
          !selectedPartnerVenue.bankAccountStatus)

      if (shouldDisplayRedirectDialog) {
        setDisplayRedirectDialog(true)
      } else {
        await navigate(offerConfirmationStepUrl)
      }
    } catch (error) {
      snackBar.error(getHumanReadableApiError(error))
    }
  }

  const methods = useForm<PublicationFormValues>({
    defaultValues: {
      id: offer.id,
      publicationMode: 'now',
      publicationDate: '',
      publicationTime: '',
      bookingAllowedMode: 'now',
      bookingAllowedDate: '',
      bookingAllowedTime: '',
    },
    mode: 'onBlur',
    resolver: zodResolver(getValidationSchema(nextBookingLimitDatetime)),
  })

  const handlePreviousStep = () => {
    void navigate(
      getIndividualOfferUrl({
        offerId: offer?.id,
        step: INDIVIDUAL_OFFER_WIZARD_STEP_IDS.SUMMARY_V2,
        mode: OFFER_WIZARD_MODE.CREATION,
        isOnboarding,
      })
    )
  }

  return (
    <FormProvider {...methods}>
      <form onSubmit={methods.handleSubmit(onPublish)} noValidate>
        <FormLayout>
          <FormLayout.Section title="Publication">
            <FormLayout.MandatoryInfo />
            <FormLayout.Row>
              <PublicationAndBookingFields maxDate={nextBookingLimitDatetime} />
            </FormLayout.Row>
            <FormLayout.Row>
              <TipsBanner className={styles['large-tips-banner']}>
                <p>
                  Dans le cas où votre offre est en instruction par l’équipe
                  Conformité, sa validation peut prendre jusqu’à 72h. <br />
                  Après validation elle sera automatiquement publiée ou
                  programmée comme vous l’avez choisi.
                </p>
              </TipsBanner>
            </FormLayout.Row>
          </FormLayout.Section>
        </FormLayout>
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
              label={
                methods.watch('publicationMode') === 'later'
                  ? "Programmer l'offre"
                  : "Publier l'offre"
              }
              iconPosition={IconPositionEnum.RIGHT}
            />
          </ActionsBarSticky.Right>
        </ActionsBarSticky>

        <RedirectToBankAccountDialog
          cancelRedirectUrl={offerConfirmationStepUrl}
          isDialogOpen={displayRedirectDialog}
        />
      </form>
    </FormProvider>
  )
}

// ts-unused-exports:disable-next-line
export const Component = IndividualOfferV2Publication
