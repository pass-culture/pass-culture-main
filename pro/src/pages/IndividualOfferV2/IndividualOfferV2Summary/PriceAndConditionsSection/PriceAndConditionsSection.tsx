import { useLocation } from 'react-router'
import useSWR from 'swr'

import { api } from '@/apiClient/api'
import type { GetIndividualOfferResponseModelV2 } from '@/apiClient/v1'
import { FieldEnum } from '@/apiClient/v1'
import {
  GET_STOCKS_EVENT_STATS_QUERY_KEY,
  GET_STOCKS_QUERY_KEY,
} from '@/commons/config/swrQueryKeys'
import { INDIVIDUAL_OFFER_WIZARD_STEP_IDS } from '@/commons/core/Offers/constants'
import { getIndividualOfferUrl } from '@/commons/core/Offers/utils/getIndividualOfferUrl'
import { computeAddressDisplayName } from '@/commons/format/venuesService'
import { useIsCaledonian } from '@/commons/hooks/useIsCaledonian'
import { useOfferWizardMode } from '@/commons/hooks/useOfferWizardMode'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import {
  convertEuroToPacificFranc,
  formatPacificFranc,
} from '@/commons/utils/convertEuroToPacificFranc'
import { formatPrice } from '@/commons/utils/formatPrice'
import { AccessibilitySummarySection } from '@/components/AccessibilitySummarySection/AccessibilitySummarySection'
import { Spinner } from '@/ui-kit/Spinner/Spinner'
import {
  type Description,
  SummaryDescriptionList,
} from '@/ui-kit/SummaryLayout/SummaryDescriptionList'
import { SummarySection } from '@/ui-kit/SummaryLayout/SummarySection'
import { SummarySubSection } from '@/ui-kit/SummaryLayout/SummarySubSection'

const EMPTY_TEXT = '-'

interface Props {
  offer: GetIndividualOfferResponseModelV2
  capabilities: FieldEnum[]
}

export const PriceAndConditionsSection = ({ offer, capabilities }: Props) => {
  const mode = useOfferWizardMode()
  const { pathname } = useLocation()
  const isOnboarding = pathname.includes('onboarding')

  const isCaledonian = useIsCaledonian()

  const editLink = getIndividualOfferUrl({
    offerId: offer.id,
    step: INDIVIDUAL_OFFER_WIZARD_STEP_IDS.TARIFS_V2,
    mode,
    isOnboarding,
  })

  function defaultValue(field: FieldEnum) {
    return offer.mandatoryFields?.includes(field) ? '' : ' - '
  }

  function buildDescriptions(sectionCapabilities: string[]): Description[] {
    const hasAndNeedsCapability = (name: FieldEnum) =>
      capabilities.includes(name) && sectionCapabilities.includes(name)

    return [
      hasAndNeedsCapability(FieldEnum.PRICE) && {
        title: 'Prix',
        isBlock: true,
        text:
          !offer.priceCategories || offer.priceCategories.length === 0
            ? defaultValue(FieldEnum.PRICE)
            : offer.priceCategories.map((priceCategory) => (
                <p key={priceCategory.id}>
                  {isCaledonian
                    ? formatPacificFranc(
                        convertEuroToPacificFranc(priceCategory.price)
                      )
                    : formatPrice(priceCategory.price)}{' '}
                  - {priceCategory.label}
                </p>
              )),
      },
      hasAndNeedsCapability(FieldEnum.STOCK) && {
        title: 'Stock',
        text: stocks?.quantity
          ? new Intl.NumberFormat('fr-FR').format(stocks.quantity)
          : 'Illimité',
      },
      hasAndNeedsCapability(FieldEnum.BOOKING_LIMIT) && {
        title: 'Date limite de réservation',
        text: stocks?.bookingLimitDatetime ? 'Oui' : 'Non',
      },
      hasAndNeedsCapability(FieldEnum.COMPLEMENTARY_INFO) && {
        title: 'Informations complémentaires',
        text:
          offer.withdrawalDetails || defaultValue(FieldEnum.COMPLEMENTARY_INFO),
      },
      hasAndNeedsCapability(FieldEnum.NO_CREDIT_LINK) && {
        title: "Lien de réservation externe en l'absence de crédit",
        text:
          offer.externalTicketOfficeUrl ||
          defaultValue(FieldEnum.NO_CREDIT_LINK),
      },
      hasAndNeedsCapability(FieldEnum.EMAIL_NOTIFICATION) && {
        title: 'Email auquel envoyer les notifications',
        text: offer.bookingEmail || defaultValue(FieldEnum.EMAIL_NOTIFICATION),
      },
    ].filter(Boolean) as Description[]
  }

  const snackBar = useSnackBar()
  const error =
    'Une erreur est survenue lors de la récupération des informations de votre stock'

  const getStockThingQuery = useSWR(
    !offer.isEvent ? [GET_STOCKS_QUERY_KEY, offer.id] : null,
    () => api.getStocks({ path: { offer_id: offer.id } }),
    {
      onError: () => snackBar.error(error),
    }
  )

  const getStocksEventStatsQuery = useSWR(
    offer.isEvent ? [GET_STOCKS_EVENT_STATS_QUERY_KEY, offer.id] : null,
    () => api.getStocksStats({ path: { offer_id: offer.id } }),
    {
      onError: () => snackBar.error(error),
    }
  )

  const stocks = getStockThingQuery.data?.stocks[0]

  if (getStockThingQuery.isLoading || getStocksEventStatsQuery.isLoading) {
    return <Spinner />
  }

  const tarifsStocksDescriptions: Description[] = buildDescriptions([
    FieldEnum.PRICE,
    FieldEnum.STOCK,
  ])

  const practicalInfosDescriptions: Description[] = buildDescriptions([
    FieldEnum.BOOKING_LIMIT,
    FieldEnum.COMPLEMENTARY_INFO,
    FieldEnum.NO_CREDIT_LINK,
    FieldEnum.EMAIL_NOTIFICATION,
  ])

  const addressDescriptions: Description[] = [
    {
      title: 'Adresse',
      text: offer.location
        ? computeAddressDisplayName(offer.location, false)
        : EMPTY_TEXT,
    },
  ]

  return (
    <SummarySection
      title="Tarifs et modalités"
      editLink={editLink}
      aria-label="Modifier les tarifs et modalités de l’offre"
    >
      <SummarySubSection title="Tarifs et stocks" shouldShowDivider={false}>
        <SummaryDescriptionList descriptions={tarifsStocksDescriptions} />
      </SummarySubSection>
      <SummarySubSection title="Où récupérer l'offre" shouldShowDivider={false}>
        <SummaryDescriptionList descriptions={addressDescriptions} />
      </SummarySubSection>
      <AccessibilitySummarySection
        accessibleItem={offer}
        accessibleWording="Accessible :"
        sectionTitle="Accessibilité de votre structure"
        shouldShowDivider={false}
      />
      <SummarySubSection
        title="Informations pratiques"
        shouldShowDivider={false}
      >
        <SummaryDescriptionList descriptions={practicalInfosDescriptions} />
      </SummarySubSection>
    </SummarySection>
  )
}
