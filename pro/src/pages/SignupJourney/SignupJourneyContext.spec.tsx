import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, useLocation } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ActivityOpenToPublic, Target } from '@/apiClient/v1'
import {
  resetSimulatorStorage,
  tryRestoreOpenToPublicFromStorage,
  tryRestoreActivityFromStorage as tryRestoreSimulatorActivityFromStorage,
  tryRestoreSiretFromStorage,
  tryRestoreTargetAudienceFromStorage,
} from '@/pages/Simulator/storage'

import {
  DEFAULT_ACTIVITY_VALUES,
  DEFAULT_ADDRESS_FORM_VALUES,
  DEFAULT_OFFERER_FORM_VALUES,
} from './constants'
import {
  type ActivityContext,
  SignupJourneyContextProvider,
  useSignupJourneyContext,
} from './SignupJourneyContext'
import {
  cleanInitialAddressStorage,
  cleanOffererStorage,
  cleanSignupJourneyStorage,
  RESTORE_ERRORS,
  saveActivityToStorage,
  saveInitialAddressToStorage,
  saveOffererToStorage,
  tryRestoreActivityFromStorage,
  tryRestoreInitialAddressFromStorage,
  tryRestoreOffererFromStorage,
} from './storage'

vi.mock('./storage', async () => {
  const actual = await vi.importActual<typeof import('./storage')>('./storage')

  return {
    ...actual,
    cleanSignupJourneyStorage: vi.fn(),
    cleanOffererStorage: vi.fn(),
    saveActivityToStorage: vi.fn(),
    saveInitialAddressToStorage: vi.fn(),
    saveOffererToStorage: vi.fn(),
    cleanInitialAddressStorage: vi.fn(),
    tryRestoreActivityFromStorage: vi.fn(),
    tryRestoreInitialAddressFromStorage: vi.fn(),
    tryRestoreOffererFromStorage: vi.fn(),
  }
})

vi.mock('@/pages/Simulator/storage', () => ({
  resetSimulatorStorage: vi.fn(),
  tryRestoreOpenToPublicFromStorage: vi.fn(),
  tryRestoreActivityFromStorage: vi.fn(),
  tryRestoreSiretFromStorage: vi.fn(),
  tryRestoreTargetAudienceFromStorage: vi.fn(),
}))

const throwNotFound = () => {
  throw new Error('nothing stored')
}

const TestConsumer = () => {
  const { activity, offerer, setOfferer, initialAddress, setInitialAddress } =
    useSignupJourneyContext()
  const { pathname } = useLocation()

  return (
    <div>
      <button
        onClick={() =>
          setOfferer({
            ...DEFAULT_OFFERER_FORM_VALUES,
            siret: '22222222200022',
          })
        }
      >
        Save offerer
      </button>
      <button onClick={() => setOfferer(null)}>Clear offerer</button>
      <button
        onClick={() =>
          setInitialAddress({
            ...DEFAULT_ADDRESS_FORM_VALUES,
            city: 'Lyon',
          })
        }
      >
        Save address
      </button>
      <button onClick={() => setInitialAddress(null)}>Clear address</button>
      <span data-testid="activity">{activity?.activity}</span>
      <span data-testid="targetCustomer">{activity?.targetCustomer}</span>
      <span data-testid="siret">{offerer?.siret}</span>
      <span data-testid="isOpenToPublic">
        {String(offerer?.isOpenToPublic)}
      </span>
      <span data-testid="initialAddress">{JSON.stringify(initialAddress)}</span>
      <span data-testid="pathname">{pathname}</span>
    </div>
  )
}

const renderProvider = (search = '') =>
  render(
    <MemoryRouter initialEntries={[`/inscription${search}`]}>
      <SignupJourneyContextProvider>
        <TestConsumer />
      </SignupJourneyContextProvider>
    </MemoryRouter>
  )

beforeEach(() => {
  vi.mocked(tryRestoreActivityFromStorage).mockImplementation(() => {
    throw new Error(RESTORE_ERRORS.NO_ACTIVITY_DATA_IN_STORAGE)
  })
  vi.mocked(tryRestoreOffererFromStorage).mockImplementation(throwNotFound)
  vi.mocked(tryRestoreInitialAddressFromStorage).mockImplementation(
    throwNotFound
  )
  vi.mocked(tryRestoreSimulatorActivityFromStorage).mockReturnValue(
    null as never
  )
  vi.mocked(tryRestoreTargetAudienceFromStorage).mockReturnValue(null as never)
  vi.mocked(tryRestoreSiretFromStorage).mockReturnValue(null as never)
  vi.mocked(tryRestoreOpenToPublicFromStorage).mockReturnValue(null as never)
})

describe('SignupJourneyContextProvider - Scenario 1: Simulator Migration (SIRET is present)', () => {
  it('loads data from simulator, saves it to standard storage, and clears simulator storage', () => {
    vi.mocked(tryRestoreSiretFromStorage).mockReturnValue(
      '22222222200022' as never
    )
    vi.mocked(tryRestoreSimulatorActivityFromStorage).mockReturnValue(
      'STRUCTURE' as never
    )
    vi.mocked(tryRestoreOpenToPublicFromStorage).mockReturnValue(
      'true' as never
    )
    vi.mocked(tryRestoreTargetAudienceFromStorage).mockReturnValue({
      individual: false,
      collective: true,
    } as never)

    renderProvider()

    expect(screen.getByTestId('siret')).toHaveTextContent('22222222200022')
    expect(screen.getByTestId('activity')).toHaveTextContent('STRUCTURE')
    expect(screen.getByTestId('isOpenToPublic')).toHaveTextContent('true')
    expect(screen.getByTestId('targetCustomer')).toHaveTextContent(
      Target.EDUCATIONAL
    )
    expect(screen.getByTestId('initialAddress')).toHaveTextContent(
      JSON.stringify(DEFAULT_ADDRESS_FORM_VALUES)
    )

    expect(saveActivityToStorage).toHaveBeenCalledTimes(1)
    expect(saveOffererToStorage).toHaveBeenCalledTimes(1)
    expect(cleanInitialAddressStorage).toHaveBeenCalledTimes(1)
    expect(resetSimulatorStorage).toHaveBeenCalledTimes(1)
  })

  it('prioritizes URL parameters over simulator storage values', () => {
    vi.mocked(tryRestoreSiretFromStorage).mockReturnValue(
      '22222222200022' as never
    )
    vi.mocked(tryRestoreSimulatorActivityFromStorage).mockReturnValue(
      'STRUCTURE' as never
    )
    vi.mocked(tryRestoreOpenToPublicFromStorage).mockReturnValue(
      'true' as never
    )

    renderProvider(
      '?siret=33333333300033&activity=COLLECTIVITE&isOpenToPublic=false&targets=INDIVIDUAL'
    )

    expect(screen.getByTestId('siret')).toHaveTextContent('33333333300033')
    expect(screen.getByTestId('activity')).toHaveTextContent('COLLECTIVITE')
    expect(screen.getByTestId('isOpenToPublic')).toHaveTextContent('false')
    expect(screen.getByTestId('targetCustomer')).toHaveTextContent(
      Target.INDIVIDUAL
    )

    expect(saveActivityToStorage).toHaveBeenCalledTimes(1)
    expect(saveOffererToStorage).toHaveBeenCalledTimes(1)
    expect(cleanInitialAddressStorage).toHaveBeenCalledTimes(1)
    expect(resetSimulatorStorage).toHaveBeenCalledTimes(1)
  })

  it('maps simulator audiences with both individual and collective to INDIVIDUAL_AND_EDUCATIONAL', () => {
    vi.mocked(tryRestoreSiretFromStorage).mockReturnValue(
      '22222222200022' as never
    )
    vi.mocked(tryRestoreTargetAudienceFromStorage).mockReturnValue({
      individual: true,
      collective: true,
    } as never)

    renderProvider()

    expect(screen.getByTestId('targetCustomer')).toHaveTextContent(
      Target.INDIVIDUAL_AND_EDUCATIONAL
    )
  })
})

describe('SignupJourneyContextProvider - Scenario 2: Standard Storage Restoration', () => {
  it('restores all contexts from the signup journey storage when no SIRET is in simulator or URL', () => {
    vi.mocked(tryRestoreActivityFromStorage).mockReturnValue({
      activity: 'STRUCTURE',
      targetCustomer: Target.EDUCATIONAL,
    } as never)
    vi.mocked(tryRestoreOffererFromStorage).mockReturnValue({
      siret: '11111111100011',
      isOpenToPublic: 'true',
    } as never)
    const storedAddress = { city: 'Paris' }
    vi.mocked(tryRestoreInitialAddressFromStorage).mockReturnValue(
      storedAddress as never
    )

    renderProvider()

    expect(screen.getByTestId('activity')).toHaveTextContent('STRUCTURE')
    expect(screen.getByTestId('targetCustomer')).toHaveTextContent(
      Target.EDUCATIONAL
    )
    expect(screen.getByTestId('siret')).toHaveTextContent('11111111100011')
    expect(screen.getByTestId('isOpenToPublic')).toHaveTextContent('true')
    expect(screen.getByTestId('initialAddress')).toHaveTextContent(
      JSON.stringify(storedAddress)
    )

    expect(saveActivityToStorage).not.toHaveBeenCalled()
    expect(saveOffererToStorage).not.toHaveBeenCalled()
    expect(cleanInitialAddressStorage).not.toHaveBeenCalled()
    expect(resetSimulatorStorage).not.toHaveBeenCalled()
  })
})

describe('SignupJourneyContextProvider - Scenario 3: Complete Fallback', () => {
  it('falls back to the absolute default values when nothing is stored and there is no URL data', () => {
    renderProvider()

    expect(screen.getByTestId('activity')).toHaveTextContent(
      DEFAULT_ACTIVITY_VALUES.activity ?? ''
    )
    expect(screen.getByTestId('siret')).toHaveTextContent(
      DEFAULT_OFFERER_FORM_VALUES.siret
    )
    expect(screen.getByTestId('initialAddress')).toHaveTextContent(
      JSON.stringify(DEFAULT_ADDRESS_FORM_VALUES)
    )

    expect(saveActivityToStorage).not.toHaveBeenCalled()
    expect(saveOffererToStorage).not.toHaveBeenCalled()
    expect(cleanInitialAddressStorage).not.toHaveBeenCalled()
    expect(resetSimulatorStorage).not.toHaveBeenCalled()
  })
})

describe('SignupJourneyContextProvider - Activity restoration', () => {
  it('restores activity during initial context hydration', () => {
    const storedActivity: ActivityContext = {
      ...DEFAULT_ACTIVITY_VALUES,
      activity: ActivityOpenToPublic.MUSEUM,
      targetCustomer: Target.EDUCATIONAL,
    }

    vi.mocked(tryRestoreActivityFromStorage).mockReturnValueOnce(
      storedActivity as never
    )
    vi.mocked(tryRestoreOffererFromStorage).mockReturnValueOnce({} as never)
    vi.mocked(tryRestoreInitialAddressFromStorage).mockReturnValueOnce(
      {} as never
    )

    renderProvider()

    expect(screen.getByTestId('activity')).toHaveTextContent(
      ActivityOpenToPublic.MUSEUM
    )
    expect(tryRestoreActivityFromStorage).toHaveBeenCalledTimes(1)
  })

  it('uses defaults without cleaning storage or navigating when no activity is stored', () => {
    renderProvider()

    expect(screen.getByTestId('activity')).toHaveTextContent(
      DEFAULT_ACTIVITY_VALUES.activity ?? ''
    )
    expect(cleanSignupJourneyStorage).not.toHaveBeenCalled()
    expect(screen.getByTestId('pathname')).toHaveTextContent('/inscription')
  })

  it('uses defaults without cleaning storage or navigating when activity restoration fails unexpectedly', () => {
    vi.mocked(tryRestoreActivityFromStorage).mockImplementation(() => {
      throw new Error('UNEXPECTED_RESTORE_ERROR')
    })

    renderProvider()

    expect(screen.getByTestId('activity')).toHaveTextContent(
      DEFAULT_ACTIVITY_VALUES.activity ?? ''
    )
    expect(cleanSignupJourneyStorage).not.toHaveBeenCalled()
    expect(screen.getByTestId('pathname')).toHaveTextContent('/inscription')
  })
})

describe('SignupJourneyContextProvider - Offerer restoration', () => {
  it('restores offerer during initial context hydration', () => {
    const storedOfferer = {
      ...DEFAULT_OFFERER_FORM_VALUES,
      siret: '11111111100011',
    }
    vi.mocked(tryRestoreActivityFromStorage).mockReturnValueOnce(
      DEFAULT_ACTIVITY_VALUES
    )
    vi.mocked(tryRestoreOffererFromStorage).mockReturnValueOnce(
      storedOfferer as never
    )
    vi.mocked(tryRestoreInitialAddressFromStorage).mockReturnValueOnce(
      DEFAULT_ADDRESS_FORM_VALUES
    )

    renderProvider()

    expect(screen.getByTestId('siret')).toHaveTextContent('11111111100011')
    expect(tryRestoreOffererFromStorage).toHaveBeenCalledTimes(1)
  })

  it('uses defaults when offerer restoration fails unexpectedly', () => {
    vi.mocked(tryRestoreActivityFromStorage).mockReturnValueOnce(
      DEFAULT_ACTIVITY_VALUES
    )
    vi.mocked(tryRestoreInitialAddressFromStorage).mockReturnValueOnce(
      DEFAULT_ADDRESS_FORM_VALUES
    )
    vi.mocked(tryRestoreOffererFromStorage).mockImplementation(() => {
      throw new Error('UNEXPECTED_RESTORE_ERROR')
    })

    renderProvider()

    expect(screen.getByTestId('siret')).toHaveTextContent(
      DEFAULT_OFFERER_FORM_VALUES.siret
    )
    expect(cleanSignupJourneyStorage).not.toHaveBeenCalled()
    expect(screen.getByTestId('pathname')).toHaveTextContent('/inscription')
  })

  it('persists offerer updates and removes stored offerer when cleared', () => {
    renderProvider()

    fireEvent.click(screen.getByRole('button', { name: 'Save offerer' }))
    expect(saveOffererToStorage).toHaveBeenCalledWith({
      ...DEFAULT_OFFERER_FORM_VALUES,
      siret: '22222222200022',
    })

    fireEvent.click(screen.getByRole('button', { name: 'Clear offerer' }))
    expect(cleanOffererStorage).toHaveBeenCalledTimes(1)
  })
})

describe('SignupJourneyContextProvider - Initial address restoration', () => {
  it('initializes the context with the stored initial address', () => {
    const storedAddress = {
      ...DEFAULT_ADDRESS_FORM_VALUES,
      city: 'Paris',
    }
    vi.mocked(tryRestoreActivityFromStorage).mockReturnValue(
      DEFAULT_ACTIVITY_VALUES
    )
    vi.mocked(tryRestoreOffererFromStorage).mockReturnValue(
      DEFAULT_OFFERER_FORM_VALUES
    )
    vi.mocked(tryRestoreInitialAddressFromStorage).mockReturnValue(
      storedAddress
    )

    renderProvider()

    expect(screen.getByTestId('initialAddress')).toHaveTextContent(
      JSON.stringify(storedAddress)
    )
    expect(tryRestoreInitialAddressFromStorage).toHaveBeenCalledWith(
      expect.any(Function)
    )
  })

  it('uses defaults without cleaning storage or navigating when no initial address is stored', () => {
    vi.mocked(tryRestoreActivityFromStorage).mockReturnValue(
      DEFAULT_ACTIVITY_VALUES
    )
    vi.mocked(tryRestoreOffererFromStorage).mockReturnValue(
      DEFAULT_OFFERER_FORM_VALUES
    )
    vi.mocked(tryRestoreInitialAddressFromStorage).mockImplementation(() => {
      throw new Error(RESTORE_ERRORS.NO_INITIAL_ADDRESS_DATA_IN_STORAGE)
    })

    renderProvider()

    expect(screen.getByTestId('initialAddress')).toHaveTextContent(
      JSON.stringify(DEFAULT_ADDRESS_FORM_VALUES)
    )
    expect(tryRestoreInitialAddressFromStorage).toHaveBeenCalledTimes(1)
    expect(cleanSignupJourneyStorage).not.toHaveBeenCalled()
    expect(screen.getByTestId('pathname')).toHaveTextContent('/inscription')
  })

  it('uses defaults without cleaning storage or navigating when address restoration fails unexpectedly', () => {
    vi.mocked(tryRestoreActivityFromStorage).mockReturnValue(
      DEFAULT_ACTIVITY_VALUES
    )
    vi.mocked(tryRestoreOffererFromStorage).mockReturnValue(
      DEFAULT_OFFERER_FORM_VALUES
    )
    vi.mocked(tryRestoreInitialAddressFromStorage).mockImplementation(() => {
      throw new Error('UNEXPECTED_RESTORE_ERROR')
    })

    renderProvider()

    expect(screen.getByTestId('initialAddress')).toHaveTextContent(
      JSON.stringify(DEFAULT_ADDRESS_FORM_VALUES)
    )
    expect(cleanSignupJourneyStorage).not.toHaveBeenCalled()
    expect(screen.getByTestId('pathname')).toHaveTextContent('/inscription')
  })

  it('persists initial address updates and removes stored address when cleared', () => {
    const savedAddress = {
      ...DEFAULT_ADDRESS_FORM_VALUES,
      city: 'Lyon',
    }

    renderProvider()

    fireEvent.click(screen.getByRole('button', { name: 'Save address' }))
    expect(saveInitialAddressToStorage).toHaveBeenCalledWith(savedAddress)
    expect(screen.getByTestId('initialAddress')).toHaveTextContent(
      JSON.stringify(savedAddress)
    )

    fireEvent.click(screen.getByRole('button', { name: 'Clear address' }))
    expect(cleanInitialAddressStorage).toHaveBeenCalledTimes(1)
    expect(screen.getByTestId('initialAddress')).toHaveTextContent('null')
  })
})
