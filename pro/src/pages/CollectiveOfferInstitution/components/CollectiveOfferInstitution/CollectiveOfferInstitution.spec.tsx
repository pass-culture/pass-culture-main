import { act, screen, waitFor, within } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { expect, it } from 'vitest'
import { axe } from 'vitest-axe'

import { api } from '@/apiClient/api'
import {
  CollectiveOfferAllowedAction,
  type EducationalInstitutionResponseModel,
  type EducationalRedactors,
} from '@/apiClient/v1'
import { DEFAULT_INSTITUTION_FORM_VALUES } from '@/commons/core/OfferEducational/constants'
import { Mode } from '@/commons/core/OfferEducational/types'
import { extractInitialInstitutionValues } from '@/commons/core/OfferEducational/utils/extractInitialInstitutionValues'
import {
  GET_DATA_ERROR_MESSAGE,
  SENT_DATA_ERROR_MESSAGE,
} from '@/commons/core/shared/constants'
import * as useSnackBar from '@/commons/hooks/useSnackBar'
import {
  defaultGetCollectiveOfferRequest,
  getCollectiveOfferFactory,
} from '@/commons/utils/factories/collectiveApiFactories'
import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import {
  type RenderWithProvidersOptions,
  renderWithProviders,
} from '@/commons/utils/renderWithProviders'

import { INSTITUTION_GENERIC_ERROR_MESSAGE } from '../../commons/constants'
import {
  type CollectiveOfferInstitutionProps,
  CollectiveOfferInstitutionScreen,
} from './CollectiveOfferInstitution'

vi.mock('@/apiClient/api', () => ({
  api: {
    getEducationalInstitutions: vi.fn(),
    getAutocompleteEducationalRedactorsForUai: vi.fn(),
    getCollectiveOfferRequest: vi.fn(),
    patchCollectiveOffersEducationalInstitution: vi.fn(),
  },
}))

vi.mock('use-debounce', async () => ({
  ...(await vi.importActual('use-debounce')),
  useDebouncedCallback: vi.fn((fn) => fn),
}))

const institutions: EducationalInstitutionResponseModel[] = [
  {
    id: 12,
    name: 'Institution 1',
    postalCode: '91190',
    city: 'Gif-sur-Yvette',
    institutionType: 'Collège',
    phoneNumber: '',
    institutionId: 'ABCDEF11',
  },
  {
    id: 24,
    name: 'Institution 2',
    postalCode: '75005',
    city: 'Paris',
    phoneNumber: '',
    institutionId: 'ABCDEF12',
    institutionType: 'Collège',
  },
  {
    id: 42,
    name: 'Institution 3',
    postalCode: '33000',
    city: 'Bordeaux',
    phoneNumber: '',
    institutionId: 'ABCDEF13',
    institutionType: 'Collège',
  },
  {
    id: 43,
    name: 'METIER ROBERT DOISNEAU',
    postalCode: '91000',
    city: 'CORBEIL-ESSONNES',
    phoneNumber: '',
    institutionType: 'LYCEE POLYVALENT',
    institutionId: 'AZERTY13',
  },
]

const renderInstitutionStep = (
  props: CollectiveOfferInstitutionProps,
  options?: RenderWithProvidersOptions
) => {
  const institution =
    props.offer.institution ??
    institutions.find(
      (item) => String(item.id) === props.initialValues.educationalInstitution
    ) ??
    null
  return renderWithProviders(
    <CollectiveOfferInstitutionScreen
      {...props}
      offer={{ ...props.offer, institution }}
    />,
    {
      storeOverrides: {
        user: { selectedPartnerVenue: makeGetVenueResponseModel({ id: 1 }) },
      },
      ...options,
    }
  )
}

describe('CollectiveOfferInstitution', () => {
  let props: CollectiveOfferInstitutionProps
  const offerId = 1
  const offer = getCollectiveOfferFactory({
    id: offerId,
    allowedActions: [CollectiveOfferAllowedAction.CAN_EDIT_INSTITUTION],
  })
  const snackBarError = vi.fn()
  const snackBarSuccess = vi.fn()

  beforeEach(async () => {
    const snackBarsImport = (await vi.importActual(
      '@/commons/hooks/useSnackBar'
    )) as ReturnType<typeof useSnackBar.useSnackBar>
    vi.spyOn(useSnackBar, 'useSnackBar').mockImplementation(() => ({
      ...snackBarsImport,
      success: snackBarSuccess,
      error: snackBarError,
    }))

    props = {
      mode: Mode.CREATION,
      initialValues: DEFAULT_INSTITUTION_FORM_VALUES,
      offer,
    }
    vi.mocked(api.getEducationalInstitutions).mockImplementation((options) => {
      const words = (options?.query?.q ?? '').trim().toLowerCase().split(/\s+/)
      const results = institutions.filter((institution) => {
        const label =
          `${institution.institutionType} ${institution.name} ${institution.city} ${institution.institutionId}`.toLowerCase()
        return words.every((word) => label.includes(word))
      })
      return Promise.resolve({
        educationalInstitutions: results,
        page: 1,
        pages: 1,
        total: results.length,
      })
    })
  })

  it('should render without accessibility violations', async () => {
    const offer = getCollectiveOfferFactory({ isPublicApi: true })
    const { container } = renderInstitutionStep({
      ...props,
      mode: Mode.EDITION,
      offer,
    })

    expect(await axe(container)).toHaveNoViolations()
  })

  it('should show banner if generate from publicApi', () => {
    const offer = getCollectiveOfferFactory({ isPublicApi: true })

    renderInstitutionStep({
      ...props,
      mode: Mode.EDITION,
      offer,
    })

    expect(
      screen.getByText(
        'Cette offre a été importée automatiquement depuis votre système de billetterie.'
      )
    ).toBeInTheDocument()
  })

  it('should disable institution form if institution is not editable', async () => {
    props.initialValues = {
      ...props.initialValues,
      educationalInstitution: '12',
    }
    renderInstitutionStep({ ...props, offer: { ...offer, allowedActions: [] } })
    expect(
      await screen.findByLabelText(
        /Nom de l’établissement scolaire ou code UAI/
      )
    ).toBeDisabled()

    expect(
      screen.getByRole('button', { name: /Enregistrer et continuer/ })
    ).toBeDisabled()
  })

  it('should display details on selected institution', async () => {
    renderInstitutionStep(props)

    const institutionInput = await screen.findByLabelText(
      /Nom de l’établissement scolaire ou code UAI/
    )

    //  Open the autocomplete select panel
    await userEvent.type(institutionInput, 'Institution')

    const optionsList = await screen.findByTestId('list')
    expect(optionsList).toBeInTheDocument()

    //  Click an option in the opened panel
    await userEvent.click(
      within(optionsList).getByText(/Collège Institution 1/)
    )

    //  The panel should be closed
    expect(optionsList).not.toBeInTheDocument()

    expect(institutionInput).toHaveValue(
      'Collège Institution 1 - Gif-sur-Yvette - ABCDEF11'
    )
    await userEvent.tab()
    expect(institutionInput).toHaveValue(
      'Collège Institution 1 - Gif-sur-Yvette - ABCDEF11'
    )
    expect(api.getAutocompleteEducationalRedactorsForUai).toHaveBeenCalledWith({
      query: { uai: 'ABCDEF11', candidate: 'preload' },
    })
  })

  it('should display the teacher visibility banner when an institution is selected', async () => {
    renderInstitutionStep({
      ...props,
      initialValues: {
        ...props.initialValues,
        educationalInstitution: '12',
      },
    })

    expect(
      await screen.findByText(
        "Ce champ est facultatif : sans enseignant renseigné, toutes les personnes de l'établissement scolaire peuvent voir et préréserver cette offre."
      )
    ).toBeInTheDocument()
  })

  it('should submit the form with right data', async () => {
    const resultingOffer = getCollectiveOfferFactory()
    vi.spyOn(
      api,
      'patchCollectiveOffersEducationalInstitution'
    ).mockResolvedValueOnce(resultingOffer)

    vi.spyOn(api, 'getAutocompleteEducationalRedactorsForUai')
      .mockResolvedValueOnce([]) // redactors preloading
      .mockResolvedValueOnce([
        {
          email: 'compte.test@education.gouv.fr',
          name: 'REDA',
          surname: 'KHTEUR',
        },
      ])

    const { router } = renderInstitutionStep(props)

    const institutionInput = screen.getByLabelText(
      /Nom de l’établissement scolaire ou code UAI/
    )
    await userEvent.type(institutionInput, 'Collège Institution 1')

    await userEvent.keyboard('{ArrowDown}{Enter}')
    expect(api.getAutocompleteEducationalRedactorsForUai).toHaveBeenCalledOnce()

    const teacherInput = screen.getByLabelText(/Prénom et nom de l’enseignant/)

    await userEvent.type(teacherInput, 'Red')
    expect(api.getAutocompleteEducationalRedactorsForUai).toHaveBeenCalledWith({
      query: { uai: 'ABCDEF11', candidate: 'Red' },
    })

    await userEvent.keyboard('{ArrowDown}{Enter}')

    await userEvent.click(
      screen.getByRole('button', { name: /Enregistrer et continuer/ })
    )
    expect(
      api.patchCollectiveOffersEducationalInstitution
    ).toHaveBeenCalledTimes(1)
    expect(
      api.patchCollectiveOffersEducationalInstitution
    ).toHaveBeenCalledWith({
      path: { offer_id: 1 },
      body: {
        educationalInstitutionId: 12,
        teacherEmail: 'compte.test@education.gouv.fr',
      },
    })
    // The success message is carried through navigation state and shown
    // by the next step, not dispatched from this screen.
    expect(router.state.location.pathname).toBe(
      `/offre/${offerId}/collectif/creation/recapitulatif`
    )
    expect(router.state.location.state).toEqual({
      successMessage:
        'Les paramètres de visibilité de votre offre ont bien été enregistrés',
    })
  })

  it('should display an error when the institution could not be saved', async () => {
    vi.spyOn(
      api,
      'patchCollectiveOffersEducationalInstitution'
    ).mockRejectedValueOnce(new Error('Ooops'))

    renderInstitutionStep(props)

    await userEvent.type(
      await screen.findByLabelText(
        /Nom de l’établissement scolaire ou code UAI/
      ),
      'Institution'
    )
    const optionsList = await screen.findByTestId('list')
    await userEvent.click(
      within(optionsList).getByText(/Collège Institution 1/)
    )

    await userEvent.click(
      screen.getByRole('button', { name: /Enregistrer et continuer/ })
    )
    expect(
      api.patchCollectiveOffersEducationalInstitution
    ).toHaveBeenCalledTimes(1)
    await waitFor(() =>
      expect(snackBarError).toHaveBeenNthCalledWith(1, SENT_DATA_ERROR_MESSAGE)
    )
  })

  it('should display institution type, name and city in select options', async () => {
    renderInstitutionStep(props)
    await userEvent.type(
      await screen.findByLabelText(
        /Nom de l’établissement scolaire ou code UAI/
      ),
      'Institution'
    )
    const optionsList = await screen.findByTestId('list')
    expect(
      await within(optionsList).findByText(
        /Collège Institution 1 - Gif-sur-Yvette/
      )
    ).toBeInTheDocument()
    expect(
      await within(optionsList).findByText(/Institution 2 - Paris/)
    ).toBeInTheDocument()
  })

  it('should trim values when searching in a SelectAutocomplete', async () => {
    renderInstitutionStep(props)

    const institutionInput = await screen.findByLabelText(
      /Nom de l’établissement scolaire ou code UAI/
    )
    await userEvent.click(institutionInput)

    await userEvent.type(institutionInput, '   Institu   ')

    const optionsList = await screen.findByTestId('list')

    expect(await within(optionsList).findAllByText(/Institution/)).toHaveLength(
      3
    )
  })

  it.each(['Red', 'KHTEUR REDA'])(
    'should clear an unselected teacher search on blur: %s',
    async (search) => {
      vi.spyOn(api, 'getAutocompleteEducationalRedactorsForUai')
        .mockResolvedValueOnce([])
        .mockResolvedValue([
          {
            email: 'compte.test@education.gouv.fr',
            name: 'REDA',
            surname: 'KHTEUR',
          },
        ])
      renderInstitutionStep({
        ...props,
        initialValues: { ...props.initialValues, educationalInstitution: '12' },
      })

      const teacherInput = screen.getByLabelText(
        /Prénom et nom de l’enseignant/
      )
      await waitFor(() => expect(teacherInput).toBeEnabled())
      await userEvent.type(teacherInput, search)
      await userEvent.tab()

      expect(teacherInput).toHaveValue('')
    }
  )

  it.each(['keyboard', 'mouse'])(
    'should retain a teacher selected with the %s on blur',
    async (selectionMethod) => {
      vi.spyOn(api, 'getAutocompleteEducationalRedactorsForUai')
        .mockResolvedValueOnce([])
        .mockResolvedValue([
          {
            email: 'compte.test@education.gouv.fr',
            name: 'REDA',
            surname: 'KHTEUR',
          },
        ])
      renderInstitutionStep({
        ...props,
        initialValues: { ...props.initialValues, educationalInstitution: '12' },
      })

      const teacherInput = screen.getByLabelText(
        /Prénom et nom de l’enseignant/
      )
      await waitFor(() => expect(teacherInput).toBeEnabled())
      await userEvent.type(teacherInput, 'Red')
      if (selectionMethod === 'keyboard') {
        await userEvent.keyboard('{ArrowDown}{Enter}')
      } else {
        await userEvent.click(
          screen.getByRole('option', { name: 'KHTEUR REDA' })
        )
      }
      await userEvent.tab()

      expect(teacherInput).toHaveValue('KHTEUR REDA')
    }
  )

  it('should submit without a teacher after clearing a request redactor search', async () => {
    vi.spyOn(api, 'getCollectiveOfferRequest').mockResolvedValueOnce({
      ...defaultGetCollectiveOfferRequest,
      redactor: {
        email: 'compte.test@education.gouv.fr',
        firstName: 'Reda',
        lastName: 'Khteur',
      },
      institution: {
        id: 12,
        city: 'Gif-sur-Yvette',
        institutionId: 'ABCDEF11',
        institutionType: 'Collège',
        name: 'Institution 1',
        postalCode: '91190',
      },
    })
    vi.spyOn(api, 'getAutocompleteEducationalRedactorsForUai')
      .mockResolvedValueOnce([])
      .mockResolvedValue([
        {
          email: 'autre@education.gouv.fr',
          name: 'REDA',
          surname: 'AUTRE',
        },
      ])
    vi.spyOn(
      api,
      'patchCollectiveOffersEducationalInstitution'
    ).mockResolvedValue(getCollectiveOfferFactory())

    renderInstitutionStep({ ...props, requestId: '1' })

    const teacherInput = await screen.findByLabelText(
      /Prénom et nom de l’enseignant/
    )
    await waitFor(() => expect(teacherInput).toHaveValue('Reda Khteur'))
    await waitFor(() => expect(teacherInput).toBeEnabled())
    await userEvent.click(teacherInput)
    await userEvent.type(teacherInput, 'Red')
    await userEvent.click(
      screen.getByRole('button', { name: /Enregistrer et continuer/ })
    )

    expect(
      api.patchCollectiveOffersEducationalInstitution
    ).toHaveBeenCalledWith({
      path: { offer_id: 1 },
      body: { educationalInstitutionId: 12, teacherEmail: null },
    })
  })

  it('should clear teacher suggestion when clearing teacher input', async () => {
    renderInstitutionStep(props)

    vi.spyOn(api, 'getAutocompleteEducationalRedactorsForUai')
      .mockResolvedValueOnce([]) // redactors preloading
      .mockResolvedValueOnce([
        {
          email: 'compte.test@education.gouv.fr',
          name: 'REDA',
          surname: 'KHTEUR',
        },
      ])

    const institutionInput = screen.getByLabelText(
      /Nom de l’établissement scolaire ou code UAI/
    )
    await userEvent.type(institutionInput, 'Collège Institution 1')

    await userEvent.keyboard('{ArrowDown}{Enter}')

    const teacherInput = screen.getByLabelText(/Prénom et nom de l’enseignant/)
    await userEvent.type(teacherInput, 'Red')

    expect(
      screen.getByRole('option', { name: 'KHTEUR REDA' })
    ).toBeInTheDocument()

    await userEvent.clear(teacherInput)

    expect(
      screen.queryByRole('option', { name: 'KHTEUR REDA' })
    ).not.toBeInTheDocument()
  })

  it('should clear teacher suggestion when clearing institution', async () => {
    renderInstitutionStep(props)
    vi.spyOn(api, 'getAutocompleteEducationalRedactorsForUai')
      .mockResolvedValueOnce([]) // redactors preloading
      .mockResolvedValueOnce([
        {
          email: 'compte.test@education.gouv.fr',
          name: 'REDA',
          surname: 'KHTEUR',
        },
      ])

    const institutionInput = screen.getByLabelText(
      /Nom de l’établissement scolaire ou code UAI/
    )
    await userEvent.type(institutionInput, 'Collège Institution 1')

    await userEvent.keyboard('{ArrowDown}{Enter}')

    const teacherInput = screen.getByLabelText(/Prénom et nom de l’enseignant/)
    await userEvent.type(teacherInput, 'Red')

    expect(
      screen.getByRole('option', { name: 'KHTEUR REDA' })
    ).toBeInTheDocument()

    await userEvent.type(
      screen.getByLabelText(/Nom de l’établissement scolaire ou code UAI/),
      ' '
    )

    expect(
      screen.queryByRole('option', { name: 'KHTEUR REDA' })
    ).not.toBeInTheDocument()
  })

  it('should ignore teacher results from the previous institution', async () => {
    let resolveSearch!: (redactors: EducationalRedactors) => void
    vi.spyOn(
      api,
      'getAutocompleteEducationalRedactorsForUai'
    ).mockImplementation(({ query }) => {
      if (query.candidate === 'preload') {
        return Promise.resolve([])
      }
      return new Promise((resolve) => {
        resolveSearch = resolve
      })
    })
    renderInstitutionStep({
      ...props,
      initialValues: { ...props.initialValues, educationalInstitution: '12' },
    })

    const teacherInput = screen.getByLabelText(/Prénom et nom de l’enseignant/)
    await waitFor(() => expect(teacherInput).toBeEnabled())
    await userEvent.type(teacherInput, 'Red')
    expect(api.getAutocompleteEducationalRedactorsForUai).toHaveBeenCalledWith({
      query: { uai: 'ABCDEF11', candidate: 'Red' },
    })

    const institutionInput = screen.getByLabelText(
      /Nom de l’établissement scolaire ou code UAI/
    )
    await userEvent.clear(institutionInput)
    await userEvent.type(institutionInput, 'Institution 2')
    await userEvent.keyboard('{ArrowDown}{Enter}')
    await waitFor(() => expect(teacherInput).toBeEnabled())
    await userEvent.click(teacherInput)

    await act(() => {
      resolveSearch([
        { email: 'red@example.com', name: 'REDA', surname: 'KHTEUR' },
      ])
    })
    expect(
      screen.queryByRole('option', { name: 'KHTEUR REDA' })
    ).not.toBeInTheDocument()
    expect(teacherInput).toHaveValue('')
  })

  it('should display an error when the teacher search fails', async () => {
    vi.spyOn(api, 'getAutocompleteEducationalRedactorsForUai')
      .mockResolvedValueOnce([])
      .mockRejectedValueOnce(new Error('Search failed'))
    renderInstitutionStep({
      ...props,
      initialValues: { ...props.initialValues, educationalInstitution: '12' },
    })

    const teacherInput = screen.getByLabelText(/Prénom et nom de l’enseignant/)
    await waitFor(() => expect(teacherInput).toBeEnabled())
    await userEvent.type(teacherInput, 'Re')
    expect(api.getAutocompleteEducationalRedactorsForUai).toHaveBeenCalledTimes(
      1
    )
    await userEvent.type(teacherInput, 'd')
    await waitFor(() =>
      expect(snackBarError).toHaveBeenCalledWith(GET_DATA_ERROR_MESSAGE)
    )
  })

  it('should clear the selected institution and disable submission when the field is cleared', async () => {
    renderInstitutionStep({
      ...props,
      initialValues: { ...props.initialValues, educationalInstitution: '12' },
    })
    const input = screen.getByLabelText(
      /Nom de l’établissement scolaire ou code UAI/
    )
    await userEvent.clear(input)
    await userEvent.tab()

    expect(input).toHaveValue('')
    expect(
      screen.getByLabelText(/Prénom et nom de l’enseignant/)
    ).toBeDisabled()
    expect(
      screen.getByRole('button', { name: /Enregistrer et continuer/ })
    ).toBeDisabled()
  })

  it('should clear the selected teacher when changing institution', async () => {
    vi.spyOn(
      api,
      'getAutocompleteEducationalRedactorsForUai'
    ).mockImplementation(({ query }) =>
      Promise.resolve(
        query.candidate === 'preload'
          ? []
          : [{ email: 'red@example.com', name: 'REDA', surname: 'KHTEUR' }]
      )
    )
    vi.spyOn(
      api,
      'patchCollectiveOffersEducationalInstitution'
    ).mockResolvedValue(getCollectiveOfferFactory())
    renderInstitutionStep({
      ...props,
      initialValues: { ...props.initialValues, educationalInstitution: '12' },
    })

    const teacherInput = screen.getByLabelText(/Prénom et nom de l’enseignant/)
    await waitFor(() => expect(teacherInput).toBeEnabled())
    await userEvent.type(teacherInput, 'Red')
    await userEvent.click(screen.getByRole('option', { name: 'KHTEUR REDA' }))
    expect(teacherInput).toHaveValue('KHTEUR REDA')

    const institutionInput = screen.getByLabelText(
      /Nom de l’établissement scolaire ou code UAI/
    )
    await userEvent.clear(institutionInput)
    await userEvent.type(institutionInput, 'Institution 2')
    await userEvent.keyboard('{ArrowDown}{Enter}')
    expect(teacherInput).toHaveValue('')
    await userEvent.click(
      screen.getByRole('button', { name: /Enregistrer et continuer/ })
    )

    expect(
      api.patchCollectiveOffersEducationalInstitution
    ).toHaveBeenCalledWith({
      path: { offer_id: 1 },
      body: { educationalInstitutionId: 24, teacherEmail: null },
    })
  })

  describe('edition', () => {
    it('shoud prefill form with initial values', async () => {
      renderInstitutionStep({
        ...props,
        mode: Mode.EDITION,
        initialValues: {
          educationalInstitution: '24',
          teacherEmail: 'teacher.teach@example.com',
        },
      })

      const institutionInput = await screen.findByLabelText(
        /Nom de l’établissement scolaire ou code UAI/
      )

      expect(institutionInput).toHaveValue(
        'Collège Institution 2 - Paris - ABCDEF12'
      )
    })

    it('should prefill form with requested information', async () => {
      const collectiveRequest = {
        ...defaultGetCollectiveOfferRequest,
        comment: 'Test unit',
        redactor: {
          email: 'compte.test@education.gouv.fr',
          firstName: 'Reda',
          lastName: 'Khteur',
        },
        institution: {
          id: 43,
          city: 'CORBEIL-ESSONNES',
          institutionId: 'AZERTY13',
          institutionType: 'LYCEE POLYVALENT',
          name: 'METIER ROBERT DOISNEAU',
          postalCode: '91000',
        },
      }
      vi.spyOn(api, 'getCollectiveOfferRequest').mockResolvedValueOnce(
        collectiveRequest
      )
      vi.spyOn(
        api,
        'patchCollectiveOffersEducationalInstitution'
      ).mockResolvedValueOnce(getCollectiveOfferFactory())

      vi.spyOn(api, 'getAutocompleteEducationalRedactorsForUai')
        .mockResolvedValueOnce([]) // redactors preloading
        .mockResolvedValueOnce([
          {
            email: 'compte.test@education.gouv.fr',
            name: 'REDA',
            surname: 'KHTEUR',
          },
        ])

      renderInstitutionStep({
        ...props,
        requestId: '1',
        mode: Mode.EDITION,
        initialValues: DEFAULT_INSTITUTION_FORM_VALUES,
      })

      const institutionInput = await screen.findByLabelText(
        /Nom de l’établissement scolaire ou code UAI */
      )

      await waitFor(() => {
        expect(institutionInput).toHaveValue(
          'LYCEE POLYVALENT METIER ROBERT DOISNEAU - CORBEIL-ESSONNES - AZERTY13'
        )
      })

      const teacherInput = await screen.findByLabelText(
        /Prénom et nom de l’enseignant/
      )

      await waitFor(() => {
        expect(teacherInput).toHaveValue('Reda Khteur')
      })
      expect(api.getEducationalInstitutions).not.toHaveBeenCalled()
      await waitFor(() =>
        expect(
          api.getAutocompleteEducationalRedactorsForUai
        ).toHaveBeenCalledWith({
          query: { uai: 'AZERTY13', candidate: 'preload' },
        })
      )

      await userEvent.click(
        screen.getByRole('button', { name: /Enregistrer et continuer/ })
      )
      expect(
        api.patchCollectiveOffersEducationalInstitution
      ).toHaveBeenCalledWith({
        path: { offer_id: 1 },
        body: {
          educationalInstitutionId: 43,
          teacherEmail: 'compte.test@education.gouv.fr',
        },
      })
    })

    it('should replace the offer institution with the one from the request', async () => {
      vi.mocked(api.getCollectiveOfferRequest).mockResolvedValueOnce(
        defaultGetCollectiveOfferRequest
      )
      renderInstitutionStep({
        ...props,
        requestId: '1',
        initialValues: { ...props.initialValues, educationalInstitution: '12' },
      })

      const input = await screen.findByLabelText(
        /Nom de l’établissement scolaire ou code UAI/
      )
      await waitFor(() =>
        expect(input).toHaveValue('LYCEE Sacré coeur - Paris - ABC123')
      )
    })

    it('should display default institution error message when institution input is not empty but institution is null', async () => {
      vi.spyOn(api, 'patchCollectiveOffersEducationalInstitution')
      renderInstitutionStep({
        ...props,
        mode: Mode.EDITION,
      })

      const institutionInput = await screen.findByLabelText(
        /Nom de l’établissement scolaire ou code UAI/
      )

      await userEvent.type(institutionInput, 'Invalid Institution')

      await userEvent.click(
        screen.getByRole('button', { name: /Enregistrer et continuer/ })
      )
      expect(
        api.patchCollectiveOffersEducationalInstitution
      ).not.toHaveBeenCalled()

      expect(
        screen.getByRole('button', { name: /Enregistrer et continuer/ })
      ).toBeDisabled()
    })

    it('should display institution specific error message when receiving an api error with form keys', async () => {
      vi.spyOn(
        api,
        'patchCollectiveOffersEducationalInstitution'
      ).mockRejectedValueOnce({
        message: '',
        name: 'ApiError',
        body: {
          educationalInstitution: [INSTITUTION_GENERIC_ERROR_MESSAGE],
        },
      })
      renderInstitutionStep({
        ...props,
        mode: Mode.EDITION,
        initialValues: {
          educationalInstitution: '24',
        },
      })
      // Change the institution so the form becomes dirty and the API is called.
      const institutionInput = await screen.findByLabelText(
        /Nom de l’établissement scolaire ou code UAI/
      )
      await userEvent.clear(institutionInput)
      await userEvent.type(institutionInput, 'Collège Institution 1')
      await userEvent.keyboard('{ArrowDown}{Enter}')

      await userEvent.click(
        screen.getByRole('button', { name: /Enregistrer et continuer/ })
      )
      expect(api.patchCollectiveOffersEducationalInstitution).toHaveBeenCalled()

      expect(screen.getByText(INSTITUTION_GENERIC_ERROR_MESSAGE)).toBeVisible()
    })
  })

  it('should have a cancel button instead of the previous step button when editing the offer', () => {
    renderInstitutionStep({ ...props, mode: Mode.EDITION })
    expect(
      screen.queryByRole('button', { name: /Étape suivante/ })
    ).not.toBeInTheDocument()

    expect(
      screen.queryByRole('button', { name: 'Annuler et quitter' })
    ).not.toBeInTheDocument()
  })

  it('should display saving information in action bar', async () => {
    renderInstitutionStep({ ...props, mode: Mode.CREATION })

    expect(screen.getByText('Brouillon enregistré')).toBeInTheDocument()

    expect(
      await screen.findByRole('button', { name: 'Enregistrer et continuer' })
    ).toBeInTheDocument()
  })

  it('should change saving information in action bar when form value change', async () => {
    renderInstitutionStep({ ...props, mode: Mode.CREATION })

    vi.spyOn(
      api,
      'getAutocompleteEducationalRedactorsForUai'
    ).mockResolvedValue([
      {
        email: 'compte.test@education.gouv.fr',
        name: 'REDA',
        surname: 'KHTEUR',
      },
    ])

    expect(screen.getByText('Brouillon enregistré')).toBeInTheDocument()

    const institutionInput = screen.getByLabelText(
      /Nom de l’établissement scolaire ou code UAI/
    )
    await userEvent.type(institutionInput, 'Collège Institution 1')

    await userEvent.keyboard('{ArrowDown}{Enter}')
    const teacherInput = screen.getByLabelText(/Prénom et nom de l’enseignant/)
    await userEvent.type(teacherInput, 'Red')

    expect(screen.getByText('Brouillon non enregistré')).toBeInTheDocument()

    expect(
      await screen.findByRole('button', { name: 'Enregistrer et continuer' })
    ).toBeInTheDocument()
  })

  it('should not disable institution input when allowedAction CAN_EDIT_INSTITUTION exist', async () => {
    props.initialValues = {
      ...props.initialValues,
      educationalInstitution: '12',
    }
    renderInstitutionStep({
      ...props,
      mode: Mode.READ_ONLY,
    })
    expect(
      await screen.findByLabelText(
        /Nom de l’établissement scolaire ou code UAI/
      )
    ).not.toBeDisabled()
    expect(screen.getByText(/Enregistrer et continuer/)).not.toBeDisabled()
  })

  it('should disable institution input when allowedAction CAN_EDIT_INSTITUTION  doesnt exist', async () => {
    props.initialValues = {
      ...props.initialValues,
      educationalInstitution: '12',
    }
    renderInstitutionStep({
      ...props,
      mode: Mode.READ_ONLY,
      offer: { ...props.offer, allowedActions: [] },
    })
    expect(
      await screen.findByLabelText(
        /Nom de l’établissement scolaire ou code UAI/
      )
    ).toBeDisabled()
    expect(
      screen.getByRole('button', { name: /Enregistrer et continuer/ })
    ).toBeDisabled()
  })

  describe('redactors preloading', () => {
    it.each([institutions[0], null])(
      'should display disabled fields without fetching in read-only mode with institution %j',
      (institution) => {
        const teacher = {
          civility: null,
          firstName: 'Camille',
          lastName: 'Dupont',
          email: 'camille.dupont@example.com',
        }
        renderInstitutionStep({
          ...props,
          mode: Mode.READ_ONLY,
          initialValues: extractInitialInstitutionValues(institution, teacher),
          offer: { ...offer, allowedActions: [], institution, teacher },
        })

        const institutionInput = screen.getByLabelText(
          /Nom de l’établissement scolaire ou code UAI/
        )
        expect(institutionInput).toBeDisabled()
        expect(institutionInput).toHaveValue(
          institution ? 'Collège Institution 1 - Gif-sur-Yvette - ABCDEF11' : ''
        )
        const teacherInput = screen.getByLabelText(
          /Prénom et nom de l’enseignant/
        )
        expect(teacherInput).toBeDisabled()
        expect(teacherInput).toHaveValue('Camille Dupont')
        expect(screen.queryByTestId('spinner')).not.toBeInTheDocument()
        expect(api.getEducationalInstitutions).not.toHaveBeenCalled()
        expect(
          api.getAutocompleteEducationalRedactorsForUai
        ).not.toHaveBeenCalled()
      }
    )

    it('should preload redactors when institution is selected', async () => {
      const resultingOffer = getCollectiveOfferFactory()
      vi.spyOn(
        api,
        'patchCollectiveOffersEducationalInstitution'
      ).mockResolvedValueOnce(resultingOffer)

      let resolvePreload!: (value: EducationalRedactors) => void
      const preloadPromise = new Promise<EducationalRedactors>((resolve) => {
        resolvePreload = resolve
      })
      vi.spyOn(api, 'getAutocompleteEducationalRedactorsForUai')
        .mockImplementationOnce(() => preloadPromise) // redactors preloading
        .mockResolvedValueOnce([
          {
            email: 'compte.test@education.gouv.fr',
            name: 'REDA',
            surname: 'KHTEUR',
          },
        ])

      renderInstitutionStep(props)

      const institutionInput = screen.getByLabelText(
        /Nom de l’établissement scolaire ou code UAI/
      )
      await userEvent.type(institutionInput, 'Collège Institution 1')

      await userEvent.keyboard('{ArrowDown}{Enter}')
      expect(
        api.getAutocompleteEducationalRedactorsForUai
      ).toHaveBeenCalledOnce()

      const teacherInput = screen.getByLabelText(
        /Prénom et nom de l’enseignant/
      )
      expect(teacherInput).toBeDisabled()

      resolvePreload([])

      await waitFor(() => {
        expect(teacherInput).toBeEnabled()
      })
    })

    it('should handle 404 Not Found error when fetching redactors', async () => {
      vi.spyOn(
        api,
        'getAutocompleteEducationalRedactorsForUai'
      ).mockRejectedValueOnce({
        status: 404,
        message: 'not found',
        name: 'ApiError',
      })
      vi.spyOn(console, 'warn').mockImplementation(vi.fn())

      renderInstitutionStep(props)

      const institutionInput = screen.getByLabelText(
        /Nom de l’établissement scolaire ou code UAI/
      )
      await userEvent.type(institutionInput, 'Collège Institution 1')

      await userEvent.keyboard('{ArrowDown}{Enter}')
      expect(
        api.getAutocompleteEducationalRedactorsForUai
      ).toHaveBeenCalledOnce()

      const teacherInput = screen.getByLabelText(
        /Prénom et nom de l’enseignant/
      )

      expect(console.warn).toHaveBeenLastCalledWith('No redactors found')

      await waitFor(() => {
        expect(teacherInput).toBeEnabled()
      })
    })

    it('should display an error if redactors fetching fails', async () => {
      vi.spyOn(
        api,
        'getAutocompleteEducationalRedactorsForUai'
      ).mockRejectedValueOnce(new Error('Ooops'))

      renderInstitutionStep(props)

      const institutionInput = screen.getByLabelText(
        /Nom de l’établissement scolaire ou code UAI/
      )
      await userEvent.type(institutionInput, 'Collège Institution 1')

      await userEvent.keyboard('{ArrowDown}{Enter}')
      expect(
        api.getAutocompleteEducationalRedactorsForUai
      ).toHaveBeenCalledOnce()

      const teacherInput = screen.getByLabelText(
        /Prénom et nom de l’enseignant/
      )

      await waitFor(() =>
        expect(snackBarError).toHaveBeenNthCalledWith(1, GET_DATA_ERROR_MESSAGE)
      )

      await waitFor(() => {
        expect(teacherInput).toBeEnabled()
      })
    })
  })
})
