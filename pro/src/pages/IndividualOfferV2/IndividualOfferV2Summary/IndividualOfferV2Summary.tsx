import { useLocation, useNavigate } from 'react-router'
import useSWR from 'swr'

import { api } from '@/apiClient/api'
import { FieldEnum } from '@/apiClient/v1'
import { GET_STOCKS_QUERY_KEY } from '@/commons/config/swrQueryKeys'
import { useIndividualOfferContext } from '@/commons/context/IndividualOfferContext/IndividualOfferContext'
import {
  INDIVIDUAL_OFFER_WIZARD_STEP_IDS,
  OFFER_WIZARD_MODE,
} from '@/commons/core/Offers/constants'
import { getIndividualOfferUrl } from '@/commons/core/Offers/utils/getIndividualOfferUrl'
import { useMusicTypes } from '@/commons/hooks/useMusicTypes'
import { useNatureFormatLabels } from '@/commons/hooks/useNatureFormatLabels'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import { ActionsBarSticky } from '@/components/ActionsBarSticky/ActionsBarSticky'
import { OfferAppPreviewV2 } from '@/components/OfferAppPreviewV2/OfferAppPreviewV2'
import { Button } from '@/design-system/Button/Button'
import {
  ButtonColor,
  ButtonVariant,
  IconPositionEnum,
} from '@/design-system/Button/types'
import strokeLeftIcon from '@/icons/stroke-left.svg'
import strokeRightIcon from '@/icons/stroke-right.svg'
import { getMusicData } from '@/pages/IndividualOfferSummary/commons/serializer'
import { Spinner } from '@/ui-kit/Spinner/Spinner'
import { SummaryAside } from '@/ui-kit/SummaryLayout/SummaryAside'
import { SummaryContent } from '@/ui-kit/SummaryLayout/SummaryContent'
import { SummaryDescriptionList } from '@/ui-kit/SummaryLayout/SummaryDescriptionList'
import { SummaryLayout } from '@/ui-kit/SummaryLayout/SummaryLayout'
import { SummarySection } from '@/ui-kit/SummaryLayout/SummarySection'
import { SummarySubSection } from '@/ui-kit/SummaryLayout/SummarySubSection'

import styles from './IndividualOfferV2Summary.module.scss'
import { OfferSectionV2 } from './OfferSectionV2/OfferSectionV2'
import { PriceAndConditionsSection } from './PriceAndConditionsSection/PriceAndConditionsSection'

const IndividualOfferV2Summary = () => {
  const { offer } = useIndividualOfferContext()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const isOnboarding = pathname.includes('onboarding')
  const { natureLabel, formatLabel } = useNatureFormatLabels(
    offer?.nature ?? null,
    offer?.format ?? null
  )
  const { musicTypes } = useMusicTypes()

  const snackBar = useSnackBar()
  const error =
    'Une erreur est survenue lors de la récupération des informations de votre stock'

  const getStockThingQuery = useSWR(
    offer?.capabilities.includes(FieldEnum.STOCK)
      ? [GET_STOCKS_QUERY_KEY, offer.id]
      : null,
    ([, offerId]) => api.getStocks({ path: { offer_id: offerId } }),
    {
      onError: () => snackBar.error(error),
    }
  )
  const stocks = getStockThingQuery.data?.stocks[0]

  if (!offer || getStockThingQuery.isLoading) {
    return <Spinner />
  }

  const { musicTypeName } = getMusicData(
    offer,
    musicTypes,
    offer?.extraData?.gtl_id || undefined
  )

  const handlePreviousStep = () => {
    void navigate(
      getIndividualOfferUrl({
        offerId: offer?.id,
        step: INDIVIDUAL_OFFER_WIZARD_STEP_IDS.TARIFS_V2,
        mode: OFFER_WIZARD_MODE.CREATION,
        isOnboarding,
      })
    )
  }

  const handleNextStep = () => {
    void navigate(
      getIndividualOfferUrl({
        offerId: offer?.id,
        step: INDIVIDUAL_OFFER_WIZARD_STEP_IDS.PUBLICATION_V2,
        mode: OFFER_WIZARD_MODE.CREATION,
        isOnboarding,
      })
    )
  }

  const nfdDescription = [
    {
      title: 'Nature',
      text: natureLabel,
    },
    {
      title: 'Format',
      text: formatLabel,
    },
  ]

  return (
    <>
      <SummaryLayout>
        <SummaryContent>
          <SummarySection
            title="Récapitulatif"
            editLink={getIndividualOfferUrl({
              offerId: offer.id,
              step: INDIVIDUAL_OFFER_WIZARD_STEP_IDS.NFD,
              mode: OFFER_WIZARD_MODE.CREATION,
              isOnboarding,
            })}
            aria-label="Modifier la nature et le format de l’offre"
            shouldShowDivider
          >
            <SummarySubSection
              title="Nature et format"
              shouldShowDivider={false}
            >
              <SummaryDescriptionList descriptions={nfdDescription} />
            </SummarySubSection>
          </SummarySection>
          <OfferSectionV2 offer={offer} capabilities={offer.capabilities} />
          <PriceAndConditionsSection
            offer={offer}
            capabilities={offer.capabilities}
            stocks={stocks}
          />
        </SummaryContent>

        <SummaryAside>
          <div className={styles['offer-creation-preview']}>
            <h2 className={styles['offer-creation-preview-title']}>
              Aperçu indicatif dans l’app
            </h2>
            <OfferAppPreviewV2
              offer={offer}
              musicType={musicTypeName}
              stocks={stocks}
            />
          </div>
        </SummaryAside>
      </SummaryLayout>
      <ActionsBarSticky hasSideNav isEmbedded>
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
            color={ButtonColor.BRAND}
            variant={ButtonVariant.PRIMARY}
            label="Étape suivante"
            onClick={handleNextStep}
            icon={strokeRightIcon}
            iconPosition={IconPositionEnum.RIGHT}
          />
        </ActionsBarSticky.Right>
      </ActionsBarSticky>
    </>
  )
}

// ts-unused-exports:disable-next-line
export const Component = IndividualOfferV2Summary
