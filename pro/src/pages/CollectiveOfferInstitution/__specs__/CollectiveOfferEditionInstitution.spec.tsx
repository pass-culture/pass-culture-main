import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { axe } from 'vitest-axe'

import { api } from '@/apiClient/api'
import { CollectiveOfferAllowedAction } from '@/apiClient/v1'
import { getCollectiveOfferFactory } from '@/commons/utils/factories/collectiveApiFactories'
import { sharedCurrentUserFactory } from '@/commons/utils/factories/storeFactories'
import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'
import type { MandatoryCollectiveOfferFromParamsProps } from '@/pages/CollectiveOffer/CollectiveOffer/components/OfferEducational/useCollectiveOfferFromParams'

import { CollectiveOfferEditionInstitution } from '../CollectiveOfferEditionInstitution'

const renderCollectiveOfferEditionInstitution = (
  path: string,
  props: MandatoryCollectiveOfferFromParamsProps = defaultProps,
  storeOverride?: any
) => {
  return renderWithProviders(<CollectiveOfferEditionInstitution {...props} />, {
    initialRouterEntries: [path],
    storeOverrides: {
      user: {
        currentUser: sharedCurrentUserFactory(),
        selectedPartnerVenue: makeGetVenueResponseModel({
          id: 1,
          allowedOnAdage: true,
        }),
      },
      ...storeOverride,
    },
  })
}

const defaultProps = {
  offer: getCollectiveOfferFactory({
    allowedActions: [CollectiveOfferAllowedAction.CAN_EDIT_INSTITUTION],
  }),
  isTemplate: false,
  offerer: undefined,
}

describe('CollectiveOfferEditionInstitution', () => {
  const institution = {
    id: 12,
    name: 'Institution 1',
    postalCode: '91190',
    city: 'Gif-sur-Yvette',
    institutionType: 'Collège',
    phoneNumber: '',
    institutionId: 'ABCDEF11',
  }

  beforeEach(() => {
    vi.spyOn(api, 'getEducationalInstitutions').mockResolvedValue({
      educationalInstitutions: [institution],
      page: 1,
      pages: 1,
      total: 1,
    })
    vi.spyOn(
      api,
      'getAutocompleteEducationalRedactorsForUai'
    ).mockResolvedValue([])
  })

  it('should render without accessibility violations', async () => {
    const { container } = renderCollectiveOfferEditionInstitution(
      '/offre/A1/collectif/etablissement'
    )

    expect(
      screen.getByRole('heading', {
        name: "Renseignez l'établissement scolaire et l'enseignant",
      })
    ).toBeInTheDocument()
    expect(await axe(container)).toHaveNoViolations()
  })

  it('should render collective offer institution form', async () => {
    renderCollectiveOfferEditionInstitution('/offre/A1/collectif/etablissement')

    expect(
      await screen.findByRole('heading', {
        name: /Modifier l'offre/,
      })
    ).toBeInTheDocument()

    expect(
      await screen.findByRole('heading', {
        name: "Renseignez l'établissement scolaire et l'enseignant",
      })
    ).toBeInTheDocument()

    expect(api.getEducationalInstitutions).not.toHaveBeenCalled()

    await userEvent.type(
      screen.getByLabelText(/Nom de l’établissement scolaire ou code UAI/),
      'Institution'
    )

    expect(
      await screen.findByRole('option', {
        name: 'Collège Institution 1 - Gif-sur-Yvette - ABCDEF11',
      })
    ).toBeInTheDocument()
    expect(api.getEducationalInstitutions).toHaveBeenCalledWith({
      query: { page: 1, perPageLimit: 50, q: 'Institution' },
    })
  })
})
