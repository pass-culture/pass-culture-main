import { useLocation } from 'react-router'

import type { GetIndividualOfferResponseModelV2 } from '@/apiClient/v1'
import { useIndividualOfferContext } from '@/commons/context/IndividualOfferContext/IndividualOfferContext'
import {
  INDIVIDUAL_OFFER_WIZARD_STEP_IDS,
  OFFER_WITHDRAWAL_TYPE_LABELS,
  OFFER_WIZARD_MODE,
} from '@/commons/core/Offers/constants'
import { getIndividualOfferUrl } from '@/commons/core/Offers/utils/getIndividualOfferUrl'
import { useMusicTypes } from '@/commons/hooks/useMusicTypes'
import { serializeOfferSectionData } from '@/pages/IndividualOfferSummary/commons/serializer'
import { SummaryDescriptionList } from '@/ui-kit/SummaryLayout/SummaryDescriptionList'
import { SummarySection } from '@/ui-kit/SummaryLayout/SummarySection'
import { SummarySubSection } from '@/ui-kit/SummaryLayout/SummarySubSection'

const EMPTY_TEXT = '-'

interface OfferSummaryProps {
  offer: GetIndividualOfferResponseModelV2
}

export const PracticalInfosSection = ({
  offer,
}: OfferSummaryProps): JSX.Element => {
  const { pathname } = useLocation()
  const isOnboarding = pathname.includes('onboarding')
  const { categories, subCategories } = useIndividualOfferContext()

  const { musicTypes } = useMusicTypes()

  const offerData = serializeOfferSectionData(
    offer,
    categories,
    subCategories,
    musicTypes
  )

  return (
    <SummarySection
      title="Informations pratiques"
      editLink={getIndividualOfferUrl({
        offerId: offer.id,
        step: INDIVIDUAL_OFFER_WIZARD_STEP_IDS.PRACTICAL_INFOS,
        mode: OFFER_WIZARD_MODE.CREATION,
        isOnboarding,
      })}
      aria-label="Modifier les infos pratiques de l'offre"
    >
      {offerData.withdrawalType && (
        <SummarySubSection
          title="Mode de retrait des billets"
          shouldShowDivider={false}
        >
          <SummaryDescriptionList
            descriptions={[
              {
                title: 'Mode de retrait des billets',
                text: OFFER_WITHDRAWAL_TYPE_LABELS[offerData.withdrawalType],
              },
            ]}
          />
        </SummarySubSection>
      )}
      <SummarySubSection
        title="Informations communiquées après la réservation"
        shouldShowDivider={false}
      >
        <SummaryDescriptionList
          descriptions={[
            {
              title: 'Informations complémentaires',
              text: offerData.withdrawalDetails || EMPTY_TEXT,
            },
          ].concat(
            offer.bookingContact
              ? {
                  title: 'Email de contact',
                  text: offerData.bookingContact || EMPTY_TEXT,
                }
              : []
          )}
        />
      </SummarySubSection>
      <SummarySubSection title="Lien de réservation" shouldShowDivider={false}>
        <SummaryDescriptionList
          descriptions={[
            {
              title: 'URL de votre site ou billetterie',
              text: offer.externalTicketOfficeUrl || EMPTY_TEXT,
            },
          ]}
        />
      </SummarySubSection>
      <SummarySubSection
        title="Notifications des réservations"
        shouldShowDivider={false}
      >
        <SummaryDescriptionList
          descriptions={[
            {
              title: 'Email auquel envoyer les notifications',
              /* istanbul ignore next: DEBT, TO FIX */
              text: offerData.bookingEmail || EMPTY_TEXT,
            },
          ]}
        />
      </SummarySubSection>
    </SummarySection>
  )
}
