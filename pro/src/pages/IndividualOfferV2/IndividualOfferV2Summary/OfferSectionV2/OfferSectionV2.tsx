import { useLocation } from 'react-router'

import type { GetIndividualOfferResponseModelV2 } from '@/apiClient/v1'
import { FieldEnum } from '@/apiClient/v1'
import {
  CULTURAL_OUTREACH_ALLOWED_ACTIVITIES,
  INDIVIDUAL_OFFER_WIZARD_STEP_IDS,
  OFFER_WIZARD_MODE,
} from '@/commons/core/Offers/constants'
import { getIndividualOfferUrl } from '@/commons/core/Offers/utils/getIndividualOfferUrl'
import { useActiveFeature } from '@/commons/hooks/useActiveFeature'
import { useAppSelector } from '@/commons/hooks/useAppSelector'
import { useMusicTypes } from '@/commons/hooks/useMusicTypes'
import { ensureSelectedPartnerVenue } from '@/commons/store/user/selectors'
import { Markdown } from '@/components/Markdown/Markdown'
import { serializeOfferSectionData } from '@/pages/IndividualOfferSummary/commons/serializer'
import {
  type Description,
  SummaryDescriptionList,
} from '@/ui-kit/SummaryLayout/SummaryDescriptionList'
import { SummarySection } from '@/ui-kit/SummaryLayout/SummarySection'
import { SummarySubSection } from '@/ui-kit/SummaryLayout/SummarySubSection'

interface OfferSummaryProps {
  offer: GetIndividualOfferResponseModelV2
  capabilities: FieldEnum[]
}

export const OfferSectionV2 = ({ offer }: OfferSummaryProps): JSX.Element => {
  const { pathname } = useLocation()
  const isOnboarding = pathname.includes('onboarding')

  const { musicTypes } = useMusicTypes()

  const offerData = serializeOfferSectionData(
    offer,
    undefined,
    undefined,
    musicTypes
  )

  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)

  const isCulturalOutreachEnabled = useActiveFeature(
    'WIP_ENABLE_CULTURAL_OUTREACH'
  )

  const canClaimCulturalOutreach =
    isCulturalOutreachEnabled &&
    selectedPartnerVenue.activity !== null &&
    CULTURAL_OUTREACH_ALLOWED_ACTIVITIES.has(selectedPartnerVenue.activity)

  function defaultValue(field: FieldEnum) {
    return offer.mandatoryFields?.includes(field) ? '' : ' - '
  }

  function buildArtisticInfoDescriptions(
    capabilities: FieldEnum[],
    offerData: ReturnType<typeof serializeOfferSectionData>
  ): Description[] {
    const hasCapability = (name: FieldEnum) => capabilities.includes(name)

    return [
      hasCapability(FieldEnum.GENRE_MUSIC) && {
        title: 'Genre musical',
        text: offerData.musicTypeName || defaultValue(FieldEnum.GENRE_MUSIC),
      },
      hasCapability(FieldEnum.INTERVENANT) && {
        title: 'Intervenant',
        text: offerData.speaker || defaultValue(FieldEnum.INTERVENANT),
      },
      hasCapability(FieldEnum.AUTHOR) && {
        title: 'Auteur',
        text: offerData.author || defaultValue(FieldEnum.AUTHOR),
      },
      hasCapability(FieldEnum.EXPLOITATION_VISA) && {
        title: 'Visa d’exploitation',
        text: offerData.visa || defaultValue(FieldEnum.EXPLOITATION_VISA),
      },
      hasCapability(FieldEnum.EAN) && {
        title: 'EAN-13',
        text: offerData.ean || defaultValue(FieldEnum.EAN),
      },
      hasCapability(FieldEnum.DIRECTOR) && {
        title: 'Metteur en scène',
        text: offerData.stageDirector || defaultValue(FieldEnum.DIRECTOR),
      },
      hasCapability(FieldEnum.PERFORMER) && {
        title: 'Interprète',
        text: offerData.performer || defaultValue(FieldEnum.PERFORMER),
      },
      hasCapability(FieldEnum.DURATION) && {
        title: 'Durée',
        text: offerData.durationMinutes
          ? `${offerData.durationMinutes} min`
          : defaultValue(FieldEnum.DURATION),
      },
    ].filter(Boolean) as Description[]
  }

  const artisticInfoDescriptions = buildArtisticInfoDescriptions(
    offer.capabilities,
    offerData
  )

  const aboutDescriptions: Description[] = [
    {
      title: 'Titre de l’offre',
      text: offerData.name || defaultValue(FieldEnum.TITLE),
    },
    ...(canClaimCulturalOutreach
      ? [
          {
            title: 'Inclut une action de médiation spécifique',
            text: offer.hasCulturalOutreachClaim ? 'Oui' : 'Non',
          },
        ]
      : []),
    {
      title: 'Description',
      stacked: true,
      isBlock: true,
      text: !offerData.description ? (
        defaultValue(FieldEnum.DESCRIPTION)
      ) : (
        <Markdown markdownText={offerData.description} />
      ),
    },
    ...artisticInfoDescriptions,
  ]

  return (
    <SummarySection
      title="Description"
      editLink={getIndividualOfferUrl({
        offerId: offer.id,
        step: INDIVIDUAL_OFFER_WIZARD_STEP_IDS.DESCRIPTION_V2,
        mode: OFFER_WIZARD_MODE.CREATION,
        isOnboarding,
      })}
      aria-label="Modifier la description de l’offre"
      shouldShowDivider
    >
      <SummarySubSection
        title="À propos de votre offre"
        shouldShowDivider={false}
      >
        <SummaryDescriptionList descriptions={aboutDescriptions} />
      </SummarySubSection>
    </SummarySection>
  )
}
