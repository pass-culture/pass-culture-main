import { useLocation } from 'react-router'
import useSWR from 'swr'

import { api } from '@/apiClient/api'
import type { GetIndividualOfferResponseModelV2 } from '@/apiClient/v1'
import { GET_STOCKS_QUERY_KEY } from '@/commons/config/swrQueryKeys'
import {
  INDIVIDUAL_OFFER_WIZARD_STEP_IDS,
  OFFER_WIZARD_MODE,
} from '@/commons/core/Offers/constants'
import { getIndividualOfferUrl } from '@/commons/core/Offers/utils/getIndividualOfferUrl'
import { useIsCaledonian } from '@/commons/hooks/useIsCaledonian'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import {
  convertEuroToPacificFranc,
  formatPacificFranc,
} from '@/commons/utils/convertEuroToPacificFranc'
import { formatPrice } from '@/commons/utils/formatPrice'
import { Spinner } from '@/ui-kit/Spinner/Spinner'
import { SummaryDescriptionList } from '@/ui-kit/SummaryLayout/SummaryDescriptionList'
import { SummarySection } from '@/ui-kit/SummaryLayout/SummarySection'

import { StockThingSection } from '../StockThingSection/StockThingSection'
import styles from './PriceCategoriesSection.module.scss'

interface Props {
  offer: GetIndividualOfferResponseModelV2
  canBeDuo?: boolean
  shouldShowDivider?: boolean
}

export const PriceCategoriesSection = ({
  offer,
  canBeDuo,
  shouldShowDivider = false,
}: Props) => {
  const { pathname } = useLocation()
  const isOnboarding = pathname.includes('onboarding')
  const snackBar = useSnackBar()

  const isCaledonian = useIsCaledonian()

  const error =
    'Une erreur est survenue lors de la récupération des informations de votre stock'

  const getStockThingQuery = useSWR(
    !offer.isEvent ? [GET_STOCKS_QUERY_KEY, offer.id] : null,
    () => api.getStocks({ path: { offer_id: offer.id } }),
    {
      onError: () => snackBar.error(error),
    }
  )

  if (getStockThingQuery.isLoading) {
    return <Spinner />
  }

  const editLink = getIndividualOfferUrl({
    offerId: offer.id,
    step: INDIVIDUAL_OFFER_WIZARD_STEP_IDS.TARIFS,
    mode: OFFER_WIZARD_MODE.CREATION,
    isOnboarding,
  })

  return (
    <SummarySection
      title="Tarifs"
      editLink={editLink}
      aria-label="Modifier les tarifs de l’offre"
      shouldShowDivider={shouldShowDivider}
    >
      {offer.isEvent ? (
        <>
          {offer.priceCategories?.map((priceCategory) => (
            <p key={priceCategory.id} className={styles['price-category']}>
              {isCaledonian
                ? formatPacificFranc(
                    convertEuroToPacificFranc(priceCategory.price)
                  )
                : formatPrice(priceCategory.price)}{' '}
              - {priceCategory.label}
            </p>
          ))}
          {canBeDuo && (
            <SummaryDescriptionList
              descriptions={[
                {
                  title: 'Accepter les réservations "Duo"',
                  text: offer.isDuo ? 'Oui' : 'Non',
                },
              ]}
            />
          )}
        </>
      ) : (
        <StockThingSection
          stock={getStockThingQuery.data?.stocks[0]}
          canBeDuo={canBeDuo}
          isDuo={offer.isDuo}
        />
      )}
    </SummarySection>
  )
}
