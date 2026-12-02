import { screen } from '@testing-library/react'
import { axe } from 'vitest-axe'

import {
  ArtistType,
  DisplayableActivity,
  FieldEnum,
  FormatEnum,
  type GetIndividualOfferResponseModelV2,
  NatureEnum,
} from '@/apiClient/v1'
import { getIndividualOfferFactory } from '@/commons/utils/factories/individualApiFactories'
import { sharedCurrentUserFactory } from '@/commons/utils/factories/storeFactories'
import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import {
  type RenderWithProvidersOptions,
  renderWithProviders,
} from '@/commons/utils/renderWithProviders'

import { OfferSectionV2 } from './OfferSectionV2'

const makeOffer = (
  overrides: Partial<GetIndividualOfferResponseModelV2> = {}
) =>
  getIndividualOfferFactory({
    id: 12,
    name: 'Ma guitare',
    description: 'Une **belle** guitare',
    nature: NatureEnum.BIEN,
    format: FormatEnum.INSTRUMENT_DE_MUSIQUE,
    ...overrides,
  })

const renderOfferSection = (
  offer: GetIndividualOfferResponseModelV2,
  {
    venueActivity = DisplayableActivity.MUSEUM,
    features = [],
    url = '/offre/individuelle/v2/12/creation/recapitulatif',
  }: {
    venueActivity?: DisplayableActivity | null
    features?: RenderWithProvidersOptions['features']
    url?: string
  } = {}
) =>
  renderWithProviders(
    <OfferSectionV2 offer={offer} capabilities={offer.capabilities} />,
    {
      initialRouterEntries: [url],
      features,
      storeOverrides: {
        staticData: {
          musicTypes: [{ canBeEvent: true, label: 'Jazz', gtl_id: '01000000' }],
        },
        user: {
          currentUser: sharedCurrentUserFactory(),
          selectedPartnerVenue: makeGetVenueResponseModel({
            id: 1,
            activity: venueActivity,
          }),
        },
      },
    }
  )

describe('<OfferSectionV2 />', () => {
  it('should have no accessibility violations', async () => {
    const { container } = renderOfferSection(makeOffer())

    expect(await axe(container)).toHaveNoViolations()
  })

  it('displays the offer title and its markdown description', () => {
    renderOfferSection(makeOffer())

    expect(screen.getByText('Ma guitare')).toBeInTheDocument()
    expect(screen.getByText('belle').tagName).toBe('STRONG')
  })

  it.each([
    { isOnboarding: false, baseUrl: '' },
    { isOnboarding: true, baseUrl: '/onboarding' },
  ])(
    'links to the description step (onboarding: $isOnboarding)',
    ({ baseUrl }) => {
      renderOfferSection(makeOffer(), {
        url: `${baseUrl}/offre/individuelle/v2/12/creation/recapitulatif`,
      })

      expect(
        screen.getByRole('link', {
          name: 'Modifier la description de l’offre',
        })
      ).toHaveAttribute(
        'href',
        `${baseUrl}/offre/individuelle/v2/12/creation/description`
      )
    }
  )

  it('only displays the artistic fields matching the offer capabilities', () => {
    renderOfferSection(
      makeOffer({
        capabilities: [
          FieldEnum.GENRE_MUSIC,
          FieldEnum.AUTHOR,
          FieldEnum.EAN,
          FieldEnum.DURATION,
        ],
        durationMinutes: 90,
        extraData: { gtl_id: '01000000', ean: '1234567890123' },
        artistOfferLinks: [
          {
            artistId: '1',
            artistType: ArtistType.AUTHOR,
            artistName: 'Victor Hugo',
          },
        ],
      })
    )

    expect(screen.getByText('Jazz')).toBeInTheDocument()
    expect(screen.getByText('Victor Hugo')).toBeInTheDocument()
    expect(screen.getByText('1234567890123')).toBeInTheDocument()
    expect(screen.getByText('90 min')).toBeInTheDocument()
    expect(screen.queryByText(/Interprète/)).not.toBeInTheDocument()
    expect(screen.queryByText(/Metteur en scène/)).not.toBeInTheDocument()
    expect(screen.queryByText(/Visa d’exploitation/)).not.toBeInTheDocument()
    expect(screen.queryByText(/Intervenant/)).not.toBeInTheDocument()
  })

  it('displays a placeholder for empty optional fields but not for mandatory ones', () => {
    renderOfferSection(
      makeOffer({
        name: '',
        description: null,
        capabilities: [FieldEnum.PERFORMER, FieldEnum.DIRECTOR],
        mandatoryFields: [FieldEnum.TITLE, FieldEnum.PERFORMER],
        extraData: {},
      })
    )

    const getValue = (title: string) =>
      screen.getByText(`${title} :`).nextElementSibling

    expect(getValue('Titre de l’offre')).toHaveTextContent(/^$/)
    expect(getValue('Interprète')).toHaveTextContent(/^$/)
    expect(getValue('Description')).toHaveTextContent('-')
    expect(getValue('Metteur en scène')).toHaveTextContent('-')
  })

  it.each([
    {
      description: 'feature is active and venue activity is allowed',
      features: ['WIP_ENABLE_CULTURAL_OUTREACH'],
      venueActivity: DisplayableActivity.MUSEUM,
      expected: true,
    },
    {
      description: 'feature is disabled',
      features: [],
      venueActivity: DisplayableActivity.MUSEUM,
      expected: false,
    },
    {
      description: 'venue activity is not allowed',
      features: ['WIP_ENABLE_CULTURAL_OUTREACH'],
      venueActivity: DisplayableActivity.RECORD_STORE,
      expected: false,
    },
    {
      description: 'venue has no activity',
      features: ['WIP_ENABLE_CULTURAL_OUTREACH'],
      venueActivity: null,
      expected: false,
    },
  ])(
    'displays the cultural outreach claim only when $description',
    ({ features, venueActivity, expected }) => {
      renderOfferSection(makeOffer({ hasCulturalOutreachClaim: true }), {
        features,
        venueActivity,
      })

      if (expected) {
        expect(
          screen.getByText('Inclut une action de médiation spécifique :')
            .nextElementSibling
        ).toHaveTextContent('Oui')
      } else {
        expect(
          screen.queryByText(/Inclut une action de médiation spécifique/)
        ).not.toBeInTheDocument()
      }
    }
  )
})
