import { screen, waitFor, within } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { Route, Routes } from 'react-router'

import { api } from '@/apiClient/api'
import type { VenueOfOffererFromSiretResponseModel } from '@/apiClient/v1'
import * as useSnackBar from '@/commons/hooks/useSnackBar'
import { sharedCurrentUserFactory } from '@/commons/utils/factories/storeFactories'
import { LOCAL_STORAGE_KEY } from '@/commons/utils/localStorageManager'
import { noop } from '@/commons/utils/noop'
import {
  type RenderWithProvidersOptions,
  renderWithProviders,
} from '@/commons/utils/renderWithProviders'
import * as storageAvailable from '@/commons/utils/storageAvailable'

import {
  DEFAULT_ADDRESS_FORM_VALUES,
  DEFAULT_OFFERER_FORM_VALUES,
} from '../constants'
import {
  SignupJourneyContext,
  type SignupJourneyContextValues,
} from '../SignupJourneyContext'
import { Offerers } from './Offerers'

const inMemoryLocalStorage = new Map<string, string>()

const initialAddress = {
  addressAutocomplete: '3 Rue de Valois 75001 Paris',
  'search-addressAutocomplete': '3 Rue de Valois 75001 Paris',
  street: '3 Rue de Valois',
  city: 'Paris',
  postalCode: '75001',
  inseeCode: '75111',
  latitude: 1.23,
  longitude: 2.34,
  coords: '',
  manuallySetAddress: false,
  banId: '',
} as const

vi.mock('@/commons/utils/localStorageManager', async () => {
  const actual = await vi.importActual('@/commons/utils/localStorageManager')
  const { createInMemoryStorageManagerMock } = await import(
    '@/commons/utils/tests/mocks/storageManager'
  )

  return {
    ...actual,
    localStorageManager: createInMemoryStorageManagerMock(
      () => inMemoryLocalStorage
    ),
  }
})

vi.mock('@/apiClient/api', () => ({
  api: {
    createOfferer: vi.fn(),
    getVenuesOfOffererFromSiret: vi.fn(),
    getOfferer: vi.fn(),
    listOfferersNames: vi.fn(),
  },
}))
vi.mock('@/commons/store/user/dispatchers/setSelectedOffererById', () => ({
  setSelectedOffererById: vi.fn(() => () => {
    const action = {
      type: 'user/setSelectedOffererById/fulfilled',
      payload: undefined,
    }

    const p: any = Promise.resolve(action)
    p.unwrap = () => Promise.resolve(action.payload)

    return p
  }),
}))

const renderOfferersScreen = async (
  contextValue: SignupJourneyContextValues,
  options?: RenderWithProvidersOptions
) => {
  renderWithProviders(
    <SignupJourneyContext.Provider value={contextValue}>
      <Routes>
        <Route
          path="/inscription/structure/recherche"
          element={<div>Offerer screen</div>}
        />
        <Route
          path="/inscription/structure/recherche/rattachement"
          element={<Offerers />}
        />
        <Route
          path="/inscription/structure/identification"
          element={<div>Authentication screen</div>}
        />
        <Route
          path="/inscription/structure/rattachement/confirmation-rattachement"
          element={<div>Confirmation screen</div>}
        />
      </Routes>
    </SignupJourneyContext.Provider>,
    {
      user: sharedCurrentUserFactory(),
      initialRouterEntries: ['/inscription/structure/recherche/rattachement'],
      ...options,
    }
  )

  expect(await screen.findByText('Ce SIRET est déjà inscrit')).toBeVisible()
}
describe('screens:SignupJourney::Offerers', () => {
  let contextValue: SignupJourneyContextValues
  let venues: VenueOfOffererFromSiretResponseModel[]
  let user: ReturnType<typeof userEvent.setup>

  beforeEach(() => {
    user = userEvent.setup()
    inMemoryLocalStorage.clear()
    contextValue = {
      activity: null,
      offerer: {
        ...DEFAULT_OFFERER_FORM_VALUES,
        name: 'Offerer Name',
        siret: '12345678933333',
        apeCode: '5610C',
        city: 'lille',
        postalCode: '59000',
        siren: '123456789',
      },
      setActivity: () => {},
      setOfferer: () => {},
      initialAddress,
      setInitialAddress: noop,
      documents: {},
      setDocument: noop,
    }

    venues = [
      {
        id: 0,
        siret: '12345678903333',
        name: 'Venue Name 0',
        publicName: 'Venue Public Name 0',
        isPermanent: false,
      },
      {
        id: 1,
        siret: null,
        name: 'Venue Name 1',
        publicName: 'Venue Public Name 1',
        isPermanent: true,
      },
      {
        id: 2,
        siret: null,
        name: 'Venue Name 2',
        publicName: 'Venue Public Name 2',
        isPermanent: true,
      },
      {
        id: 3,
        siret: null,
        name: 'Venue Name 3',
        publicName: 'Venue Public Name 3',
        isPermanent: true,
      },
    ]

    vi.spyOn(api, 'getVenuesOfOffererFromSiret').mockResolvedValue({
      offererName: 'Offerer Name',
      offererSiren: '123456789',
      venues,
    })
  })

  it.each([
    ['offerer is null', { offerer: null }],
    ['offerer is default', { offerer: DEFAULT_OFFERER_FORM_VALUES }],
    ['address is null', { initialAddress: null }],
    ['address is default', { initialAddress: DEFAULT_ADDRESS_FORM_VALUES }],
  ])('cleans storage and redirects to search when %s', async (_name, value) => {
    inMemoryLocalStorage.set(LOCAL_STORAGE_KEY.NEW_STRUCTURE_OFFERER, 'offerer')
    inMemoryLocalStorage.set(
      LOCAL_STORAGE_KEY.NEW_STRUCTURE_OFFERER_INITIAL_ADDRESS,
      'address'
    )
    inMemoryLocalStorage.set(
      LOCAL_STORAGE_KEY.NEW_STRUCTURE_ACTIVITY,
      'activity'
    )
    inMemoryLocalStorage.set('unrelated', 'keep')

    renderWithProviders(null, {
      user: sharedCurrentUserFactory(),
      initialRouterEntries: ['/inscription/structure/rattachement'],
      routes: [
        {
          path: '/inscription/structure/recherche',
          element: <div>Offerer screen</div>,
        },
        {
          path: '/inscription/structure/rattachement',
          element: (
            <SignupJourneyContext.Provider
              value={{ ...contextValue, ...value }}
            >
              <Offerers />
            </SignupJourneyContext.Provider>
          ),
        },
      ],
    })

    expect(await screen.findByText('Offerer screen')).toBeInTheDocument()
    expect(
      inMemoryLocalStorage.has(LOCAL_STORAGE_KEY.NEW_STRUCTURE_OFFERER)
    ).toBe(false)
    expect(
      inMemoryLocalStorage.has(
        LOCAL_STORAGE_KEY.NEW_STRUCTURE_OFFERER_INITIAL_ADDRESS
      )
    ).toBe(false)
    expect(
      inMemoryLocalStorage.has(LOCAL_STORAGE_KEY.NEW_STRUCTURE_ACTIVITY)
    ).toBe(false)
    expect(inMemoryLocalStorage.get('unrelated')).toBe('keep')
  })

  it('should render component', async () => {
    await renderOfferersScreen(contextValue)
    expect(screen.getByText('Offerer Name')).toBeInTheDocument()

    expect(
      await screen.findByRole('button', {
        name: 'Voir plus de structures',
      })
    ).toBeInTheDocument()

    expect(
      screen.queryByRole('button', {
        name: 'Voir moins de structures',
      })
    ).not.toBeInTheDocument()

    expect(
      await screen.findByRole('button', { name: 'Rejoindre cet espace' })
    ).toBeInTheDocument()

    expect(
      screen.queryByRole('button', {
        name: 'Ajouter une nouvelle structure',
      })
    ).not.toBeInTheDocument()

    expect(
      screen.queryByText(
        'Vous souhaitez ajouter une nouvelle structure à cet espace ?'
      )
    ).not.toBeInTheDocument()

    expect(screen.getByRole('link', { name: 'Retour' })).toBeVisible()
  })

  it('should render component without venue creation', async () => {
    await renderOfferersScreen(contextValue)

    expect(
      await screen.findByRole('button', { name: 'Rejoindre cet espace' })
    ).toBeInTheDocument()

    expect(
      screen.queryByText(
        'Vous souhaitez ajouter une nouvelle structure à cet espace ?'
      )
    ).not.toBeInTheDocument()

    expect(
      screen.queryByRole('button', {
        name: 'Ajouter une nouvelle structure',
      })
    ).not.toBeInTheDocument()
  })

  it('should not display venues with sirets', async () => {
    await renderOfferersScreen(contextValue)

    expect(screen.queryByText('Venue Public Name 0')).not.toBeInTheDocument()
  })

  it('should not display "show more"', async () => {
    // toggle venues list is displayed only when venues length > 2
    venues.pop()
    await renderOfferersScreen(contextValue)

    expect(screen.getByText('Offerer Name')).toBeInTheDocument()

    expect(screen.getByText('Venue Public Name 2')).toBeInTheDocument()

    expect(
      screen.queryByRole('button', {
        name: 'Afficher plus de structures',
      })
    ).not.toBeInTheDocument()

    expect(
      screen.queryByRole('button', {
        name: 'Afficher moins de structures',
      })
    ).not.toBeInTheDocument()
  })

  it('should toggle venues list', async () => {
    await renderOfferersScreen(contextValue)

    expect(screen.queryByText('Venue Public Name 3')).not.toBeInTheDocument()

    await user.click(screen.getByText('Voir plus de structures'))

    await waitFor(() => {
      expect(
        screen.queryByRole('button', {
          name: 'Voir plus de structures',
        })
      ).not.toBeInTheDocument()
    })

    expect(
      screen.getByRole('button', {
        name: 'Voir moins de structures',
      })
    ).toBeInTheDocument()

    expect(screen.queryByText('Venue Public Name 3')).toBeVisible()

    await user.click(screen.getByText('Voir moins de structures'))

    expect(
      screen.getByRole('button', {
        name: 'Voir plus de structures',
      })
    ).toBeInTheDocument()

    expect(
      screen.queryByRole('button', {
        name: 'Voir moins de structures',
      })
    ).not.toBeInTheDocument()
  })

  it('should redirect only local authority to offerer authentication on add offerer button click', async () => {
    const contextValueForLocalAuthority = {
      activity: null,
      offerer: {
        ...DEFAULT_OFFERER_FORM_VALUES,
        name: 'Trifoulli les Oies',
        siret: '12345678933333',
        apeCode: '8411Z',
      },
      setActivity: () => {},
      setOfferer: () => {},
      initialAddress,
      setInitialAddress: noop,
      documents: {},
      setDocument: noop,
    }

    await renderOfferersScreen(contextValueForLocalAuthority)

    await user.click(
      screen.getByRole('button', {
        name: 'Ajouter une nouvelle structure',
      })
    )

    expect(screen.getByText('Authentication screen')).toBeInTheDocument()
  })

  it('should redirect to offerer on back button click', async () => {
    await renderOfferersScreen(contextValue)

    await user.click(screen.getByRole('link', { name: 'Retour' }))

    expect(screen.getByText('Offerer screen')).toBeInTheDocument()
  })

  it('should display add a venue button for local authority', async () => {
    const contextValueForLocalAuthority = {
      activity: null,
      offerer: {
        ...DEFAULT_OFFERER_FORM_VALUES,
        name: 'Trifoulli les Oies',
        siret: '12345678933333',
        apeCode: '8411Z',
      },
      setActivity: () => {},
      setOfferer: () => {},
      initialAddress,
      setInitialAddress: noop,
      documents: {},
      setDocument: noop,
    }

    await renderOfferersScreen(contextValueForLocalAuthority)
    expect(
      await screen.findByText('Ajouter une nouvelle structure')
    ).toBeInTheDocument()
  })

  describe('modal handling', () => {
    it('should display confirmation dialog when user want to be linked to the structure', async () => {
      await renderOfferersScreen(contextValue)

      await user.click(
        screen.getByRole('button', { name: 'Rejoindre cet espace' })
      )
      expect(
        await screen.findByText('Rejoindre cet espace ?')
      ).toBeInTheDocument()
    })

    it('should not link offerer to user when they cancel', async () => {
      await renderOfferersScreen(contextValue)

      await user.click(
        screen.getByRole('button', { name: 'Rejoindre cet espace' })
      )

      expect(
        await screen.findByText('Rejoindre cet espace ?')
      ).toBeInTheDocument()

      await user.click(await screen.findByText('Annuler'))

      expect(screen.getByText('Rejoindre cet espace ?')).not.toBeVisible()
      expect(api.createOfferer).not.toHaveBeenCalled()
    })

    it('should link offerer to user when they confirm', async () => {
      vi.spyOn(storageAvailable, 'storageAvailable').mockImplementation(
        () => false
      )
      await renderOfferersScreen(contextValue)
      vi.spyOn(api, 'createOfferer').mockResolvedValue(expect.anything())
      vi.spyOn(api, 'listOfferersNames').mockResolvedValue(expect.anything())
      vi.spyOn(api, 'getOfferer').mockResolvedValue(expect.anything())

      await user.click(
        screen.getByRole('button', { name: 'Rejoindre cet espace' })
      )

      const dialog = screen.getByRole('dialog')
      const confirmButton = within(dialog).getByRole('button', {
        name: 'Rejoindre cet espace',
      })

      await user.click(confirmButton)
      expect(api.createOfferer).toHaveBeenCalledWith({
        body: {
          city: 'lille',
          name: 'Offerer Name',
          postalCode: '59000',
          siren: '123456789',
        },
      })
      expect(await screen.findByText('Confirmation screen')).toBeInTheDocument()
    })

    it('should display error message when createOfferer fails', async () => {
      const snackBarError = vi.fn()
      vi.spyOn(useSnackBar, 'useSnackBar').mockImplementation(() => ({
        success: vi.fn(),
        error: snackBarError,
      }))

      vi.spyOn(storageAvailable, 'storageAvailable').mockImplementation(
        () => false
      )
      await renderOfferersScreen(contextValue)

      const apiError = {
        status: 400,
        body: {},
        message: 'Bad Request',
      }
      vi.spyOn(api, 'createOfferer').mockRejectedValueOnce(apiError)

      await user.click(
        screen.getByRole('button', { name: 'Rejoindre cet espace' })
      )

      const dialog = screen.getByRole('dialog')
      const confirmButton = within(dialog).getByRole('button', {
        name: 'Rejoindre cet espace',
      })

      await user.click(confirmButton)

      await waitFor(() => {
        expect(snackBarError).toHaveBeenCalledWith(
          'Impossible de lier votre compte à cette structure.'
        )
      })

      expect(screen.queryByText('Confirmation screen')).not.toBeInTheDocument()
    })
  })
})
