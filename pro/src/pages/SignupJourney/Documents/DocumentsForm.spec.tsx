import { screen, waitFor } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { axe } from 'vitest-axe'

import { EligibilityDocument } from '@/apiClient/v1'
import * as analytics from '@/app/App/analytics/firebase'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'
import { SIGNUP_STEP_IDS } from '@/components/SignupStepper/constants'

import { DocumentsForm } from './DocumentsForm'

const onSubmit = vi.fn()
const logEvent = vi.fn()
const documentsPath = '/inscription/structure/documents'

const renderDocumentsForm = () =>
  renderWithProviders(null, {
    initialRouterEntries: [documentsPath],
    routes: [
      {
        path: documentsPath,
        element: (
          <DocumentsForm
            mandatoryEligibilityDocuments={[]}
            onSubmit={onSubmit}
          />
        ),
      },
      {
        path: '/inscription/structure/activite',
        element: <div>Page activité</div>,
      },
    ],
  })

const uploadDocuments = async () => {
  const inputs = screen.getAllByLabelText(
    /Une description détaillée de vos offres/
  )
  const diplomas = new File(['diploma'], 'diploma.pdf', {
    type: 'application/pdf',
  })
  const criminalRecords = new File(['record'], 'record.pdf', {
    type: 'application/pdf',
  })
  const pictures = new File(['picture'], 'picture.pdf', {
    type: 'application/pdf',
  })

  await userEvent.upload(inputs[0], diplomas)
  await screen.findByText('diploma.pdf')
  await userEvent.upload(inputs[1], criminalRecords)
  await screen.findByText('record.pdf')
  await userEvent.upload(inputs[2], pictures)
  await screen.findByText('picture.pdf')

  return { diplomas, criminalRecords, pictures }
}

describe('<DocumentsForm />', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    onSubmit.mockResolvedValue(undefined)
    vi.spyOn(analytics, 'useAnalytics').mockReturnValue({ logEvent })
    window.history.replaceState(null, '', documentsPath)
  })

  afterEach(() => {
    window.history.replaceState(null, '', '/')
  })

  it('should render without accessibility violations', async () => {
    const { container } = renderDocumentsForm()

    await screen.findByRole('button', { name: 'Continuer' })

    expect(await axe(container)).toHaveNoViolations()
  })

  it('should require all three document fields before submitting', async () => {
    renderDocumentsForm()

    await userEvent.click(screen.getByRole('button', { name: 'Continuer' }))

    await waitFor(() => {
      for (const input of screen.getAllByLabelText(
        /Une description détaillée de vos offres/
      )) {
        expect(input).toHaveAttribute('aria-invalid', 'true')
      }
    })
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('should submit the selected files by document type and track continuing', async () => {
    renderDocumentsForm()
    const { diplomas, criminalRecords, pictures } = await uploadDocuments()

    await userEvent.click(screen.getByRole('button', { name: 'Continuer' }))

    await waitFor(() =>
      expect(onSubmit).toHaveBeenCalledExactlyOnceWith({
        [EligibilityDocument.DIPLOMAS]: [diplomas],
        [EligibilityDocument.CRIMINAL_RECORDS]: [criminalRecords],
        [EligibilityDocument.SHOP_PICTURES]: [pictures],
      })
    )
    expect(logEvent).toHaveBeenCalledWith(
      Events.CLICKED_ONBOARDING_FORM_NAVIGATION,
      {
        from: documentsPath,
        to: SIGNUP_STEP_IDS.VALIDATION,
        used: 'Continuer',
      }
    )
  })

  it('should display an API error on the corresponding document field', async () => {
    onSubmit.mockRejectedValueOnce({
      name: 'ApiError',
      message: 'Invalid document',
      body: { [EligibilityDocument.DIPLOMAS]: 'Document invalide' },
    })
    renderDocumentsForm()
    await uploadDocuments()

    await userEvent.click(screen.getByRole('button', { name: 'Continuer' }))

    expect(
      (await screen.findAllByText('Document invalide')).length
    ).toBeGreaterThan(0)
    expect(
      screen.getAllByLabelText(/Une description détaillée de vos offres/)[0]
    ).toHaveAttribute('aria-invalid', 'true')
  })

  it('should navigate back to the activity page and track the action', async () => {
    renderDocumentsForm()

    await userEvent.click(screen.getByRole('link', { name: 'Retour' }))

    expect(screen.getByText('Page activité')).toBeVisible()
    expect(logEvent).toHaveBeenCalledWith(
      Events.CLICKED_ONBOARDING_FORM_NAVIGATION,
      {
        from: documentsPath,
        to: SIGNUP_STEP_IDS.ACTIVITY,
        used: 'Retour',
      }
    )
  })
})
