import { screen, waitFor } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { axe } from 'vitest-axe'

import { api } from '@/apiClient/api'
import {
  ActivityOpenToPublic,
  EligibilityDocument,
  Target,
  TargetAudience,
} from '@/apiClient/v1'
import { noop } from '@/commons/utils/noop'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'
import { SnackBarContainer } from '@/components/SnackBarContainer/SnackBarContainer'

import {
  DEFAULT_ACTIVITY_VALUES,
  DEFAULT_ADDRESS_FORM_VALUES,
  DEFAULT_DOCUMENTS_PAYLOAD,
  DEFAULT_OFFERER_FORM_VALUES,
} from '../constants'
import {
  SignupJourneyContext,
  type SignupJourneyContextValues,
} from '../SignupJourneyContext'
import { Documents } from './Documents'
import * as documentsForm from './DocumentsForm'

vi.mock('@/apiClient/api', () => ({
  api: {
    simulateSignup: vi.fn(),
    uploadEligibiliyDocuments: vi.fn(),
  },
}))

const addFiles = vi.fn()
const activity = {
  ...DEFAULT_ACTIVITY_VALUES,
  activity: ActivityOpenToPublic.BOOKSTORE,
  targetCustomer: Target.INDIVIDUAL_AND_EDUCATIONAL,
}
const offerer = {
  ...DEFAULT_OFFERER_FORM_VALUES,
  siret: '12345678901234',
  isOpenToPublic: 'true',
}
const contextValue: SignupJourneyContextValues = {
  documentsPayload: DEFAULT_DOCUMENTS_PAYLOAD,
  initialAddress: DEFAULT_ADDRESS_FORM_VALUES,
  activity,
  setActivity: noop,
  offerer,
  setOfferer: noop,
  setInitialAddress: noop,
  addFiles,
}

const renderDocuments = (overrides: Partial<SignupJourneyContextValues> = {}) =>
  renderWithProviders(
    <SignupJourneyContext.Provider value={{ ...contextValue, ...overrides }}>
      <Documents />
      <SnackBarContainer />
    </SignupJourneyContext.Provider>
  )

const submitDocuments = async () => {
  const inputs = await screen.findAllByLabelText(
    /Une description détaillée de vos offres/
  )
  const files = ['diploma.pdf', 'record.pdf', 'picture.pdf'].map(
    (name) => new File(['content'], name, { type: 'application/pdf' })
  )
  for (const [index, file] of files.entries()) {
    await userEvent.upload(inputs[index], file)
    await screen.findByText(file.name)
  }
  await userEvent.click(screen.getByRole('button', { name: 'Continuer' }))
  return files
}

describe('<Documents />', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(api.simulateSignup).mockResolvedValue({
      eligibilityDocuments: [EligibilityDocument.DIPLOMAS],
      messages: [],
    })
    vi.mocked(api.uploadEligibiliyDocuments).mockResolvedValue(undefined)
  })

  it('should render without accessibility violations', async () => {
    const { container } = renderDocuments()

    await screen.findByRole('heading', { name: 'Vos justificatifs' })

    expect(await axe(container)).toHaveNoViolations()
  })

  it('should display a spinner while the simulation is loading', async () => {
    vi.mocked(api.simulateSignup).mockImplementationOnce(
      () => new Promise(() => {})
    )
    renderDocuments()

    expect(await screen.findByRole('status')).toHaveTextContent(
      'Chargement en cours'
    )
    expect(screen.queryByRole('heading')).not.toBeInTheDocument()
  })

  it.each([
    {
      targetCustomer: Target.INDIVIDUAL_AND_EDUCATIONAL,
      targets: [TargetAudience.INDIVIDUAL, TargetAudience.COLLECTIVE],
    },
    { targetCustomer: Target.INDIVIDUAL, targets: [TargetAudience.INDIVIDUAL] },
    {
      targetCustomer: Target.EDUCATIONAL,
      targets: [TargetAudience.COLLECTIVE],
    },
    { targetCustomer: undefined, targets: [] },
  ])(
    'should simulate signup with targets $targets',
    async ({ targetCustomer, targets }) => {
      const formSpy = vi.spyOn(documentsForm, 'DocumentsForm')
      renderDocuments({
        activity: {
          ...DEFAULT_ACTIVITY_VALUES,
          activity: ActivityOpenToPublic.BOOKSTORE,
          targetCustomer,
        },
      })

      await waitFor(() =>
        expect(api.simulateSignup).toHaveBeenCalledExactlyOnceWith({
          body: {
            activity: ActivityOpenToPublic.BOOKSTORE,
            isOpenToPublic: true,
            siret: '12345678901234',
            targets,
          },
        })
      )
      await waitFor(() =>
        expect(formSpy).toHaveBeenLastCalledWith(
          expect.objectContaining({
            mandatoryEligibilityDocuments: [EligibilityDocument.DIPLOMAS],
          }),
          undefined
        )
      )
      formSpy.mockRestore()
    }
  )

  it.each([
    {
      activity: DEFAULT_ACTIVITY_VALUES,
      offerer: contextValue.offerer,
    },
    {
      activity: contextValue.activity,
      offerer: DEFAULT_OFFERER_FORM_VALUES,
    },
  ])(
    'should skip simulation when activity or siret is missing',
    async (value) => {
      renderDocuments(value)

      await screen.findByRole('heading', { name: 'Vos justificatifs' })
      expect(api.simulateSignup).not.toHaveBeenCalled()
    }
  )

  it('should add selected files to the context and request an upload', async () => {
    renderDocuments()

    const [diploma, record, picture] = await submitDocuments()

    await waitFor(() =>
      expect(api.uploadEligibiliyDocuments).toHaveBeenCalledOnce()
    )
    expect(addFiles).toHaveBeenCalledTimes(3)
    expect(addFiles).toHaveBeenCalledWith(
      [diploma],
      EligibilityDocument.DIPLOMAS
    )
    expect(addFiles).toHaveBeenCalledWith(
      [record],
      EligibilityDocument.CRIMINAL_RECORDS
    )
    expect(addFiles).toHaveBeenCalledWith(
      [picture],
      EligibilityDocument.SHOP_PICTURES
    )
  })

  it.each([
    {
      error: new Error('Échec du téléchargement'),
      message: 'Échec du téléchargement',
    },
    {
      error: 'failure',
      message: 'Erreur lors de la sauveguarde des documents',
    },
  ])(
    'should show a notification when upload fails',
    async ({ error, message }) => {
      vi.mocked(api.uploadEligibiliyDocuments).mockRejectedValueOnce(error)
      renderDocuments()

      await submitDocuments()

      expect(await screen.findByText(message)).toBeVisible()
    }
  )

  it('should pass API upload errors to the form', async () => {
    vi.mocked(api.uploadEligibiliyDocuments).mockRejectedValueOnce({
      name: 'ApiError',
      message: 'Invalid document',
      body: { [EligibilityDocument.DIPLOMAS]: 'Document invalide' },
    })
    renderDocuments()

    await submitDocuments()

    await waitFor(() =>
      expect(
        screen.getAllByLabelText(/Une description détaillée de vos offres/)[0]
      ).toHaveAttribute('aria-invalid', 'true')
    )
    expect(screen.getAllByText('Document invalide').length).toBeGreaterThan(0)
  })
})
