import { screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'

import { api } from '@/apiClient/api'
import {
  FieldEnum,
  FormatEnum,
  type GetIndividualOfferResponseModelV2,
  NatureEnum,
} from '@/apiClient/v1'
import { IndividualOfferContext } from '@/commons/context/IndividualOfferContext/IndividualOfferContext'
import {
  getIndividualOfferFactory,
  individualOfferContextValuesFactory,
} from '@/commons/utils/factories/individualApiFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { Component as IndividualOfferV2Summary } from './IndividualOfferV2Summary'

vi.mock('@/components/DisplayOfferInAppLink/DisplayOfferInAppLink', () => ({
  DisplayOfferInAppLink: () => null,
}))
vi.mock('@/components/OfferAppPreview/OfferAppPreview', () => ({
  OfferAppPreview: () => null,
}))
vi.mock(
  '@/pages/IndividualOfferSummary/components/MediaSection/MediaSection',
  () => ({
    MediaSection: () => null,
  })
)
vi.mock('./OfferSectionV2/OfferSectionV2', () => ({
  OfferSectionV2: () => <p>Détails de l’offre</p>,
}))
vi.mock('./PriceAndConditionsSection/PriceAndConditionsSection', () => ({
  PriceAndConditionsSection: () => <p>Tarifs et modalités de l’offre</p>,
}))

const natures = [
  {
    nature: NatureEnum.BIEN,
    label: 'Bien',
    formats: [
      {
        format: FormatEnum.INSTRUMENT_DE_MUSIQUE,
        label: 'Instrument et matériel de musique',
        domains: [],
      },
    ],
  },
  {
    nature: NatureEnum.EVENEMENT,
    label: 'Événement',
    formats: [{ format: FormatEnum.CONCERT, label: 'Concert', domains: [] }],
  },
]

const renderSummary = (
  offer: GetIndividualOfferResponseModelV2 | null = getIndividualOfferFactory({
    id: 12,
    nature: NatureEnum.BIEN,
    format: FormatEnum.INSTRUMENT_DE_MUSIQUE,
  })
) =>
  renderWithProviders(null, {
    initialRouterEntries: ['/offre/individuelle/v2/12/creation/recapitulatif'],
    routes: [
      {
        path: '/offre/individuelle/v2/:offerId/creation/recapitulatif',
        element: (
          <IndividualOfferContext.Provider
            value={individualOfferContextValuesFactory({ offer })}
          >
            <IndividualOfferV2Summary />
          </IndividualOfferContext.Provider>
        ),
      },
      {
        path: '/offre/individuelle/v2/:offerId/creation/tarifs-modalites',
        element: <h2>Tarifs et modalités</h2>,
      },
      {
        path: '/offre/individuelle/v2/:offerId/creation/publication',
        element: <h2>Publication</h2>,
      },
    ],
  })

describe('<IndividualOfferV2Summary />', () => {
  beforeEach(() => {
    vi.spyOn(api, 'getNatureFormatDomain').mockResolvedValue(natures)
  })

  it('displays the labels returned by the nature and format API', async () => {
    renderSummary()

    expect(await screen.findByText('Bien')).toBeInTheDocument()
    expect(
      screen.getAllByText('Instrument et matériel de musique')
    ).toHaveLength(2)
    expect(screen.queryByText('INSTRUMENT_DE_MUSIQUE')).not.toBeInTheDocument()
    expect(api.getNatureFormatDomain).toHaveBeenCalledOnce()
  })

  it('keeps displaying the summary while the labels are loading', () => {
    vi.spyOn(api, 'getNatureFormatDomain').mockImplementation(
      () => new Promise(() => {})
    )
    renderSummary()

    expect(screen.getByText('Détails de l’offre')).toBeInTheDocument()
    expect(screen.getByText('Nature :')).toBeInTheDocument()
  })

  it('does not display labels when values are absent', async () => {
    renderSummary(getIndividualOfferFactory({ nature: null, format: null }))

    await screen.findByText('Nature :')
    expect(screen.queryByText('Bien')).not.toBeInTheDocument()
    expect(
      screen.queryByText('Instrument et matériel de musique')
    ).not.toBeInTheDocument()
  })

  it('does not use a format label from another nature', async () => {
    renderSummary(
      getIndividualOfferFactory({
        nature: NatureEnum.BIEN,
        format: FormatEnum.CONCERT,
      })
    )

    expect(await screen.findByText('Bien')).toBeInTheDocument()
    expect(screen.queryByText('Concert')).not.toBeInTheDocument()
  })

  it('hides the non-interactive preview label from screen readers', () => {
    vi.spyOn(api, 'getNatureFormatDomain').mockImplementation(
      () => new Promise(() => {})
    )
    vi.spyOn(api, 'getMusicTypes').mockImplementation(
      () => new Promise(() => {})
    )
    renderSummary(
      getIndividualOfferFactory({
        description: 'Description longue '.repeat(20),
      })
    )

    const label = screen.getByText('Afficher plus...')
    expect(label).toBeVisible()
    expect(label).toHaveAttribute('aria-hidden', 'true')
  })

  it('displays the music genre resolved from the offer in the preview', async () => {
    vi.spyOn(api, 'getMusicTypes').mockResolvedValue([
      { gtl_id: '01000000', label: 'Jazz', canBeEvent: true },
    ])
    renderSummary(
      getIndividualOfferFactory({
        capabilities: [FieldEnum.GENRE_MUSIC],
        extraData: { gtl_id: '01010000' },
      })
    )

    expect(await screen.findByText('Jazz')).toBeVisible()
  })

  it('keeps navigation to the previous step', async () => {
    const user = userEvent.setup()
    const { router } = renderSummary()

    await user.click(screen.getByRole('button', { name: 'Étape précédente' }))

    expect(router.state.location.pathname).toBe(
      '/offre/individuelle/v2/12/creation/tarifs-modalites'
    )
  })

  it('navigates to the publication step', async () => {
    const user = userEvent.setup()
    const { router } = renderSummary()

    await user.click(screen.getByRole('button', { name: 'Étape suivante' }))

    expect(router.state.location.pathname).toBe(
      '/offre/individuelle/v2/12/creation/publication'
    )
    expect(
      screen.getByRole('heading', { name: 'Publication' })
    ).toBeInTheDocument()
  })

  it('links to the nature and format step', async () => {
    renderSummary()

    await screen.findByText('Bien')
    expect(
      screen.getByRole('link', {
        name: 'Modifier la nature et le format de l’offre',
      })
    ).toHaveAttribute(
      'href',
      '/offre/individuelle/v2/12/creation/nature-format-domaine'
    )
  })

  it('displays a spinner while the offer is not loaded', () => {
    vi.spyOn(api, 'getNatureFormatDomain').mockImplementation(
      () => new Promise(() => {})
    )
    renderSummary(null)

    expect(screen.getByTestId('spinner')).toBeInTheDocument()
    expect(screen.queryByText('Récapitulatif')).not.toBeInTheDocument()
  })
})
