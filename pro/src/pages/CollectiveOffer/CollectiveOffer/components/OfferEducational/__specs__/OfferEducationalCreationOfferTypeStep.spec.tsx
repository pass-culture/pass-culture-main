import { screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { axe } from 'vitest-axe'

import { MAX_DESCRIPTION_LENGTH } from '@/commons/core/OfferEducational/constants'
import { sharedCurrentUserFactory } from '@/commons/utils/factories/storeFactories'
import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { defaultCreationProps } from '../__tests-utils__/defaultProps'
import {
  OfferEducational,
  type OfferEducationalProps,
} from '../OfferEducational'

window.HTMLElement.prototype.scrollIntoView = vi.fn()

function renderComponent(props: OfferEducationalProps) {
  const user = sharedCurrentUserFactory()
  return renderWithProviders(<OfferEducational {...props} />, {
    user,
    storeOverrides: {
      user: {
        currentUser: user,
        selectedPartnerVenue: makeGetVenueResponseModel({
          id: 1,
        }),
      },
    },
  })
}

describe('screens | OfferEducational : creation offer type step', () => {
  let props: OfferEducationalProps

  beforeEach(() => {
    props = defaultCreationProps
  })

  it('should render without accessibility violations', async () => {
    const { container } = renderComponent(props)

    expect(await axe(container)).toHaveNoViolations()
  })

  it('should display the right fields and titles', async () => {
    renderComponent(props)

    const formatSelect = await screen.findByLabelText('Formats')
    expect(formatSelect).toBeInTheDocument()
    expect(formatSelect).toBeEnabled()
    expect(formatSelect).toHaveValue('')

    const titleInput = await screen.findByLabelText(/Titre de l’offre/)
    expect(titleInput).toBeEnabled()
    expect(titleInput).toHaveValue('')
    expect(titleInput.getAttribute('placeholder')).toBeNull()

    expect(screen.getByText('0/110')).toBeInTheDocument()

    const descriptionTextArea = await screen.findByLabelText(
      /Décrivez ici votre projet et son interêt pédagogique */
    )
    expect(descriptionTextArea).toBeEnabled()
    expect(descriptionTextArea).toHaveValue('')

    expect(screen.getByText('0/3000')).toBeInTheDocument()

    const durationInput = screen.getByLabelText(
      /Indiquez la durée de l’évènement/
    )
    expect(durationInput).toBeInTheDocument()
    expect(durationInput).toBeEnabled()
    expect(durationInput).toHaveValue('')
  })

  describe('domains', () => {
    beforeEach(() => {
      props = {
        ...props,
        domainsOptions: [
          {
            label: 'Domain 1',
            id: '1',
            nationalPrograms: [{ id: 1, name: 'nationalProgram1' }],
          },
          { label: 'Domain 2', id: '2', nationalPrograms: [] },
          { label: 'Domain 3', id: '3', nationalPrograms: [] },
        ],
      }
    })

    it('should require user to select a domain', async () => {
      renderComponent(props)
      await userEvent.click(
        await screen.findByLabelText('Domaines artistiques')
      )

      const descriptionField = await screen.findByRole('textbox', {
        name: /Décrivez ici votre projet/,
      })
      await userEvent.type(descriptionField, 'X')

      await userEvent.click(
        screen.getByRole('button', { name: 'Enregistrer et continuer' })
      )

      expect(
        screen.getByText('Veuillez renseigner un domaine')
      ).toBeInTheDocument()
    })

    it('should enable user to select domains', async () => {
      renderComponent(props)

      await userEvent.click(
        await screen.findByLabelText('Domaines artistiques')
      )

      await userEvent.click(await screen.findByLabelText(/Domain 2/))

      await userEvent.click(await screen.findByLabelText('Formats'))

      expect(
        screen.queryByText('Veuillez renseigner un domaine')
      ).not.toBeInTheDocument()
    })
  })

  describe('national systems', () => {
    it('should allow user to select national systems', async () => {
      renderComponent(props)

      const domainsSelect = await screen.findByLabelText(
        /Domaines artistiques */
      )
      await userEvent.click(domainsSelect)
      await userEvent.click(await screen.findByText('domain1'))

      const nationalProgramsSelect = await screen.findByLabelText(
        /Dispositif national */
      )
      await userEvent.click(nationalProgramsSelect)
      await userEvent.selectOptions(nationalProgramsSelect, '1')
      await userEvent.tab()

      expect(screen.getByText('nationalProgram1')).toBeInTheDocument()
    })
  })

  describe('formats', () => {
    it('should be able to select a format', async () => {
      renderComponent(props)
      const selectFormat = await screen.findByLabelText('Formats')

      await userEvent.click(selectFormat)

      await userEvent.click(
        screen.getByRole('checkbox', { name: 'Atelier de pratique' })
      )

      expect(
        screen.getByRole('button', { name: /Atelier de pratique/ })
      ).toBeInTheDocument()
    })
  })

  describe('title, description and duration inputs', () => {
    it('should require a title with less than 110 chars (and truncate longer strings)', async () => {
      renderComponent(props)
      const titleMaxLength = 110

      const titleInput = await screen.findByLabelText(/Titre de l’offre/)
      expect(titleInput).toHaveValue('')
      expect(screen.getByText(`0/${titleMaxLength}`)).toBeInTheDocument()

      await userEvent.click(titleInput)
      await userEvent.tab()

      expect(
        await screen.findByText('Veuillez renseigner un titre')
      ).toBeInTheDocument()

      const title = `a valid title ${Array.from({ length: 50 }).map(() => 'test ')}`
      await userEvent.type(titleInput, title)

      expect(
        screen.getByText(`${titleMaxLength}/${titleMaxLength}`)
      ).toBeInTheDocument()

      expect(titleInput).toHaveValue(title.slice(0, titleMaxLength))
    })

    it('should require a description with less than 1500 chars (and truncate longer strings)', async () => {
      renderComponent(props)
      const descMaxLength = MAX_DESCRIPTION_LENGTH

      const description = await screen.findByLabelText(
        /Décrivez ici votre projet et son interêt pédagogique */
      )
      expect(description).toHaveValue('')
      expect(screen.getByText(`0/${descMaxLength}`)).toBeInTheDocument()

      const descriptionString =
        'my description that is valid' +
        Array.from({ length: 140 }).map(() => 'description pour tester')

      // hack - to be fixed
      await userEvent.click(description)
      await userEvent.paste(descriptionString)

      expect(descriptionString).toContain(description.textContent)

      expect(
        screen.getByText(`${descMaxLength}/${descMaxLength}`)
      ).toBeInTheDocument()

      expect(description.textContent).toHaveLength(descMaxLength)
    })
  })
})
