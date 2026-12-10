import { fireEvent, screen } from '@testing-library/react'

import { FieldEnum, type LocationResponseModelV2 } from '@/apiClient/v1'
import * as useIsCaledonian from '@/commons/hooks/useIsCaledonian'
import * as useNatureFormatLabels from '@/commons/hooks/useNatureFormatLabels'
import {
  getIndividualOfferFactory,
  getOfferStockFactory,
} from '@/commons/utils/factories/individualApiFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'
import { truncateAtWord } from '@/commons/utils/string'

import { OfferAppPreviewV2 } from './OfferAppPreviewV2'
import styles from './OfferAppPreviewV2.module.scss'

const location: LocationResponseModelV2 = {
  id: 1,
  banId: null,
  city: 'Paris',
  departmentCode: '75',
  inseeCode: null,
  isManualEdition: false,
  isVenueLocation: false,
  label: 'Salle de concert',
  latitude: 48.86,
  longitude: 2.35,
  postalCode: '75001',
  street: '1 rue de Paris',
}

describe('OfferAppPreviewV2', () => {
  beforeEach(() => {
    vi.spyOn(useNatureFormatLabels, 'useNatureFormatLabels').mockReturnValue({
      natureLabel: 'Événement',
      formatLabel: 'Concert',
      isLoading: false,
      error: undefined,
    })
  })

  it('displays the physical offer details and makes the full image credit accessible', () => {
    const credit =
      'Photographie réalisée par Arthur et conservée dans les archives du théâtre municipal'
    const offer = getIndividualOfferFactory({
      name: 'Concert de jazz',
      description: 'Un concert exceptionnel',
      capabilities: [FieldEnum.GENRE_MUSIC],
      location,
      activeMediation: {
        authorId: null,
        thumbUrl: 'https://example.com/image.jpg',
        alternativeText: 'Une scène de théâtre',
        credit,
      },
    })

    renderWithProviders(<OfferAppPreviewV2 offer={offer} musicType="Jazz" />)

    expect(screen.getByText('Concert')).toBeVisible()
    expect(screen.getByText('Jazz')).toBeVisible()
    expect(screen.getByText('Concert de jazz')).toBeVisible()
    expect(screen.getByText('Un concert exceptionnel')).toBeVisible()
    expect(screen.getByText('Salle de concert')).toBeVisible()
    expect(screen.getByText('1 rue de Paris 75001 Paris')).toBeVisible()
    const image = screen.getByRole('img', { name: 'Une scène de théâtre' })
    expect(image).toHaveAccessibleDescription(`Crédit image : ${credit}`)
    expect(screen.getByText(truncateAtWord(credit, 50))).toHaveAttribute(
      'aria-hidden',
      'true'
    )
    expect(screen.getByText(credit)).toHaveClass(styles['visually-hidden'])
  })

  it.each([
    { stockPrice: undefined, isCaledonian: false, expected: '-' },
    { stockPrice: 0, isCaledonian: false, expected: 'Gratuit' },
    { stockPrice: 12, isCaledonian: false, expected: '12,00 €' },
    { stockPrice: 20, isCaledonian: true, expected: '2 385 F' },
  ])(
    'displays the stock price $stockPrice (Caledonian: $isCaledonian)',
    ({ stockPrice, isCaledonian, expected }) => {
      vi.spyOn(useIsCaledonian, 'useIsCaledonian').mockReturnValue(isCaledonian)
      const offer = getIndividualOfferFactory({ location })

      renderWithProviders(
        <OfferAppPreviewV2
          offer={offer}
          stocks={
            stockPrice === undefined
              ? undefined
              : getOfferStockFactory({ price: stockPrice })
          }
        />
      )

      expect(screen.getByText(expected)).toBeVisible()
    }
  )

  it('displays a placeholder when the image fails to load', () => {
    const offer = getIndividualOfferFactory({
      activeMediation: {
        authorId: null,
        thumbUrl: 'https://example.com/image.jpg',
        alternativeText: 'Une scène de théâtre',
        credit: null,
      },
    })

    renderWithProviders(<OfferAppPreviewV2 offer={offer} />)

    fireEvent.error(screen.getByRole('img', { name: 'Une scène de théâtre' }))

    expect(
      screen.getByText('Image corrompue, veuillez ajouter une nouvelle image')
    ).toBeVisible()
  })

  it('shows the online location for a digital offer', () => {
    const offer = getIndividualOfferFactory({
      capabilities: [FieldEnum.OFFER_URL],
      url: 'https://example.com/offre',
      location,
    })

    renderWithProviders(<OfferAppPreviewV2 offer={offer} />)

    expect(screen.getByText('En ligne')).toBeVisible()
    expect(screen.getByText('https://example.com/offre')).toBeVisible()
    expect(screen.queryByText('Salle de concert')).not.toBeInTheDocument()
    expect(screen.getByText('Pas d’image')).toBeVisible()
  })

  it('uses the partner name when the physical location has no label', () => {
    const offer = getIndividualOfferFactory({
      location: { ...location, label: null },
    })

    renderWithProviders(<OfferAppPreviewV2 offer={offer} />)

    expect(screen.getByText(offer.venue.name)).toBeVisible()
    expect(screen.getByText('1 rue de Paris 75001 Paris')).toBeVisible()
  })
})
