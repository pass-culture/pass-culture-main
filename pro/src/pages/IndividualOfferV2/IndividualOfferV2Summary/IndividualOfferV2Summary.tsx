import { useLocation, useNavigate } from 'react-router'

import { useIndividualOfferContext } from '@/commons/context/IndividualOfferContext/IndividualOfferContext'
import {
  INDIVIDUAL_OFFER_WIZARD_STEP_IDS,
  OFFER_WIZARD_MODE,
} from '@/commons/core/Offers/constants'
import { getIndividualOfferUrl } from '@/commons/core/Offers/utils/getIndividualOfferUrl'
import { useNatureFormatLabels } from '@/commons/hooks/useNatureFormatLabels'
import { ActionsBarSticky } from '@/components/ActionsBarSticky/ActionsBarSticky'
import { DisplayOfferInAppLink } from '@/components/DisplayOfferInAppLink/DisplayOfferInAppLink'
import { OfferAppPreview } from '@/components/OfferAppPreview/OfferAppPreview'
import { Button } from '@/design-system/Button/Button'
import {
  ButtonColor,
  ButtonVariant,
  IconPositionEnum,
} from '@/design-system/Button/types'
import strokeLeftIcon from '@/icons/stroke-left.svg'
import phoneStrokeIcon from '@/icons/stroke-phone.svg'
import strokeRightIcon from '@/icons/stroke-right.svg'
import { Spinner } from '@/ui-kit/Spinner/Spinner'
import { SummaryAside } from '@/ui-kit/SummaryLayout/SummaryAside'
import { SummaryContent } from '@/ui-kit/SummaryLayout/SummaryContent'
import { SummaryDescriptionList } from '@/ui-kit/SummaryLayout/SummaryDescriptionList'
import { SummaryLayout } from '@/ui-kit/SummaryLayout/SummaryLayout'
import { SummarySection } from '@/ui-kit/SummaryLayout/SummarySection'
import { SummarySubSection } from '@/ui-kit/SummaryLayout/SummarySubSection'
import { SvgIcon } from '@/ui-kit/SvgIcon/SvgIcon'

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

  if (!offer) {
    return <Spinner />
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
          />
        </SummaryContent>

        <SummaryAside>
          <div className={styles['offer-creation-preview-title']}>
            <SvgIcon
              src={phoneStrokeIcon}
              alt=""
              className={styles['icon-info-phone']}
            />
            <h2 className={styles.title}>Aperçu dans l’app</h2>
          </div>

          <OfferAppPreview offer={offer} />

          <DisplayOfferInAppLink
            id={offer.id}
            variant={ButtonVariant.SECONDARY}
            label="Visualiser dans l’app"
          />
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
