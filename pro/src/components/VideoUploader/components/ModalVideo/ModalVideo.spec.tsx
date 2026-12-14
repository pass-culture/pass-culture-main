import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { api } from '@/apiClient/api'
import type { ApiRequestOptions, ApiResult } from '@/apiClient/compat'
import { ApiError } from '@/apiClient/compat'
import * as useAnalytics from '@/app/App/analytics/firebase'
import { getIndividualOfferFactory } from '@/commons/utils/factories/individualApiFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'
import { VideoUploaderContextProvider } from '@/pages/IndividualOffer/IndividualOfferMedia/commons/context/VideoUploaderContext/VideoUploaderContext'

import { ModalVideo } from './ModalVideo'

const mockLogEvent = vi.fn()

describe('ModalVideo', () => {
  const user = userEvent.setup()
  it.each(['', '   '])(
    'shows an accessible error and focuses an empty description (%j)',
    async (descriptionValue) => {
      const getMetadata = vi
        .spyOn(api, 'getOfferVideoMetadata')
        .mockResolvedValue({})
      const onClose = vi.fn()
      renderWithProviders(
        <VideoUploaderContextProvider
          offerId={1}
          initialVideoData={{
            videoUrl: 'https://www.youtube.com/watch?v=25ztioI37oc',
          }}
        >
          <ModalVideo
            isOpen
            onClose={onClose}
            addVideoRef={{ current: null }}
            editVideoRef={{ current: null }}
          />
        </VideoUploaderContextProvider>
      )

      const checkbox = screen.getByRole('checkbox', {
        name: /^Ajouter une description textuelle détaillée/,
      })
      await user.click(checkbox)
      const description = screen.getByRole('textbox', {
        name: /^Description textuelle pour les malvoyants/,
      })
      if (descriptionValue) {
        await user.type(description, descriptionValue)
      }

      await user.click(screen.getByRole('button', { name: 'Ajouter' }))

      const errorMessage = 'Veuillez renseigner une description textuelle.'
      expect(description).toHaveFocus()
      expect(description).toHaveAttribute('aria-invalid', 'true')
      expect(description).toHaveAccessibleDescription(
        expect.stringContaining(errorMessage)
      )
      expect(
        screen
          .getAllByRole('alert')
          .some((alert) => within(alert).queryByText(errorMessage))
      ).toBe(true)
      expect(getMetadata).not.toHaveBeenCalled()
      expect(onClose).not.toHaveBeenCalled()

      await user.type(description, 'Description de la vidéo')
      expect(description).toHaveAttribute('aria-invalid', 'false')
      expect(screen.queryByText(errorMessage)).not.toBeInTheDocument()

      await user.clear(description)
      await user.click(screen.getByRole('button', { name: 'Ajouter' }))
      await user.click(checkbox)
      expect(screen.queryByText(errorMessage)).not.toBeInTheDocument()

      await user.click(screen.getByRole('button', { name: 'Ajouter' }))
      expect(getMetadata).toHaveBeenCalled()
      expect(onClose).toHaveBeenCalledOnce()
    }
  )

  it('should render an heading, a cancel button, a save button and a field', () => {
    renderWithProviders(
      <ModalVideo
        isOpen={true}
        onClose={() => {}}
        addVideoRef={{ current: null }}
        editVideoRef={{ current: null }}
      />
    )

    waitFor(() => {
      expect(
        screen.getByRole('heading', { name: 'Ajouter une vidéo' })
      ).toBeInTheDocument()
    })

    expect(screen.getByRole('button', { name: 'Annuler' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Ajouter' })).toBeInTheDocument()
    expect(screen.getByLabelText('Lien URL Youtube')).toBeInTheDocument()
  })

  it('should show an error when adding a video without a URL', async () => {
    const getMetadata = vi.spyOn(api, 'getOfferVideoMetadata')
    renderWithProviders(
      <VideoUploaderContextProvider offerId={1} initialVideoData={{}}>
        <ModalVideo
          isOpen
          onClose={() => {}}
          addVideoRef={{ current: null }}
          editVideoRef={{ current: null }}
        />
      </VideoUploaderContextProvider>
    )

    await user.click(screen.getByRole('button', { name: 'Ajouter' }))

    const videoUrl = screen.getByRole('textbox', { name: 'Lien URL Youtube' })
    expect(videoUrl).toHaveAttribute('aria-invalid', 'true')
    expect(videoUrl).toHaveAccessibleDescription(
      expect.stringContaining(
        'Veuillez renseigner une URL provenant de la plateforme Youtube. Les chaînes ne sont pas acceptées.'
      )
    )
    expect(getMetadata).not.toHaveBeenCalled()
  })

  it('should show the video description field when the checkbox is checked', async () => {
    const offer = getIndividualOfferFactory({ videoData: {} })

    renderWithProviders(
      <VideoUploaderContextProvider
        offerId={offer.id}
        initialVideoData={offer.videoData}
      >
        <ModalVideo
          isOpen={true}
          onClose={() => {}}
          addVideoRef={{ current: null }}
          editVideoRef={{ current: null }}
        />
      </VideoUploaderContextProvider>
    )

    const checkbox = screen.getByRole('checkbox', {
      name: /^Ajouter une description textuelle détaillée/,
    })
    expect(checkbox).not.toBeChecked()
    expect(
      screen.queryByRole('textbox', {
        name: /^Description textuelle pour les malvoyants/,
      })
    ).not.toBeInTheDocument()

    await user.click(checkbox)

    expect(checkbox).toBeChecked()
    const description = screen.getByRole('textbox', {
      name: /^Description textuelle pour les malvoyants/,
    })
    expect(description).toHaveAttribute('maxLength', '3000')
    expect(screen.getByText('0/3000')).toBeInTheDocument()
    await user.type(description, 'Description de la vidéo')
    expect(description).toHaveValue('Description de la vidéo')

    await user.click(checkbox)
    expect(
      screen.queryByRole('textbox', {
        name: /^Description textuelle pour les malvoyants/,
      })
    ).not.toBeInTheDocument()

    await user.click(checkbox)
    expect(
      screen.getByRole('textbox', {
        name: /^Description textuelle pour les malvoyants/,
      })
    ).toHaveValue('')
  })

  it('should show and clear the existing video description when editing a video', async () => {
    const offer = getIndividualOfferFactory({
      videoData: { videoDescription: 'Description existante' },
    })

    renderWithProviders(
      <VideoUploaderContextProvider
        offerId={offer.id}
        initialVideoData={offer.videoData}
      >
        <ModalVideo
          isOpen={true}
          onClose={() => {}}
          addVideoRef={{ current: null }}
          editVideoRef={{ current: null }}
        />
      </VideoUploaderContextProvider>
    )

    expect(
      screen.getByRole('checkbox', {
        name: /^Ajouter une description textuelle détaillée/,
      })
    ).toBeChecked()
    expect(
      screen.getByRole('textbox', {
        name: /^Description textuelle pour les malvoyants/,
      })
    ).toHaveValue('Description existante')

    const checkbox = screen.getByRole('checkbox', {
      name: /^Ajouter une description textuelle détaillée/,
    })
    await user.click(checkbox)
    await user.click(checkbox)

    expect(
      screen.getByRole('textbox', {
        name: /^Description textuelle pour les malvoyants/,
      })
    ).toHaveValue('')
  })

  it('should display error and log wrong url', async () => {
    vi.spyOn(useAnalytics, 'useAnalytics').mockImplementation(() => ({
      logEvent: mockLogEvent,
    }))

    const offer = getIndividualOfferFactory({
      videoData: {},
    })

    renderWithProviders(
      <VideoUploaderContextProvider
        offerId={offer.id}
        initialVideoData={offer.videoData}
      >
        <ModalVideo
          isOpen={true}
          onClose={() => {}}
          addVideoRef={{ current: null }}
          editVideoRef={{ current: null }}
        />
      </VideoUploaderContextProvider>
    )

    waitFor(() => {
      expect(
        screen.getByRole('heading', { name: 'Ajouter une vidéo' })
      ).toBeInTheDocument()
    })

    await user.type(screen.getByLabelText('Lien URL Youtube'), 'fake url')
    await user.tab()

    expect(
      screen.getByText(
        'Veuillez renseigner une URL valide. Ex : https://exemple.com'
      )
    ).toBeInTheDocument()
    expect(mockLogEvent).toHaveBeenCalled()
  })

  it('should display api error', async () => {
    vi.spyOn(api, 'getOfferVideoMetadata').mockRejectedValue(
      new ApiError(
        {} as ApiRequestOptions,
        {
          status: 400,
          body: {
            videoUrl: 'api error',
          },
        } as ApiResult,
        ''
      )
    )

    const offer = getIndividualOfferFactory({
      videoData: {},
    })

    renderWithProviders(
      <VideoUploaderContextProvider
        offerId={offer.id}
        initialVideoData={offer.videoData}
      >
        <ModalVideo
          isOpen={true}
          onClose={() => {}}
          addVideoRef={{ current: null }}
          editVideoRef={{ current: null }}
        />
      </VideoUploaderContextProvider>
    )

    waitFor(() => {
      expect(
        screen.getByRole('heading', { name: 'Ajouter une vidéo' })
      ).toBeInTheDocument()
    })

    await user.type(
      screen.getByLabelText('Lien URL Youtube'),
      'https://www.youtube.com/watch?v=25ztioI37oc'
    )

    await user.click(screen.getByRole('button', { name: 'Ajouter' }))

    expect(screen.getByText('api error')).toBeInTheDocument()
  })

  it('should get video meta data on click on "Ajouter"', async () => {
    vi.spyOn(api, 'getOfferVideoMetadata').mockResolvedValue({
      videoDuration: 3,
      videoThumbnailUrl: 'http://youtube.image.com',
      videoTitle: 'Ma super vidéo',
      videoUrl: 'http://youtube.url',
    })

    const offer = getIndividualOfferFactory({
      videoData: {},
    })

    renderWithProviders(
      <VideoUploaderContextProvider
        offerId={offer.id}
        initialVideoData={offer.videoData}
      >
        <ModalVideo
          isOpen={true}
          onClose={() => {}}
          addVideoRef={{ current: null }}
          editVideoRef={{ current: null }}
        />
      </VideoUploaderContextProvider>
    )

    waitFor(() => {
      expect(
        screen.getByRole('heading', { name: 'Ajouter une vidéo' })
      ).toBeInTheDocument()
    })

    await user.type(
      screen.getByLabelText('Lien URL Youtube'),
      'https://www.youtube.com/watch?v=25ztioI37oc'
    )

    await user.click(screen.getByRole('button', { name: 'Ajouter' }))

    expect(api.getOfferVideoMetadata).toHaveBeenCalled()
  })

  it('should discard the url and the description when cancelling', async () => {
    vi.spyOn(api, 'getOfferVideoMetadata').mockRejectedValue(
      new ApiError(
        {} as ApiRequestOptions,
        { status: 400, body: { videoUrl: 'api error' } } as ApiResult,
        ''
      )
    )
    const initialVideoUrl = 'https://www.youtube.com/watch?v=25ztioI37oc'
    const initialVideoDescription = 'Description existante'
    const offer = getIndividualOfferFactory({
      videoData: {
        videoUrl: initialVideoUrl,
        videoDescription: initialVideoDescription,
      },
    })

    renderWithProviders(
      <VideoUploaderContextProvider
        offerId={offer.id}
        initialVideoData={offer.videoData}
      >
        <ModalVideo
          isOpen={true}
          onClose={() => {}}
          addVideoRef={{ current: null }}
          editVideoRef={{ current: null }}
        />
      </VideoUploaderContextProvider>
    )

    const urlInput = screen.getByLabelText('Lien URL Youtube')
    const checkbox = screen.getByRole('checkbox', {
      name: /^Ajouter une description textuelle détaillée/,
    })
    const getDescriptionInput = () =>
      screen.getByRole('textbox', {
        name: /^Description textuelle pour les malvoyants/,
      })

    await user.clear(urlInput)
    await user.type(urlInput, 'https://www.youtube.com/watch?v=bX2Oz6l1Z0s')
    await user.clear(getDescriptionInput())
    await user.type(getDescriptionInput(), 'Nouvelle description')
    await user.click(screen.getByRole('button', { name: 'Ajouter' }))

    expect(screen.getByText('api error')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Annuler' }))

    expect(urlInput).toHaveValue(initialVideoUrl)
    expect(getDescriptionInput()).toHaveValue(initialVideoDescription)
    expect(screen.queryByText('api error')).not.toBeInTheDocument()

    await user.click(checkbox)
    await user.click(screen.getByRole('button', { name: 'Annuler' }))

    expect(checkbox).toBeChecked()
    expect(getDescriptionInput()).toHaveValue(initialVideoDescription)
  })
})
