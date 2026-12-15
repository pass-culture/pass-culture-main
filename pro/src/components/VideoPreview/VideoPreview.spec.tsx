import { fireEvent, screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'

import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { VideoPreview } from './VideoPreview'

describe('VideoPreview', () => {
  it('should show preview', () => {
    renderWithProviders(
      <VideoPreview
        videoDuration={180}
        videoThumbnailUrl={'http://youtube.image.com'}
        videoTitle={'Ma super vidéo'}
        videoDescription={'Description de la vidéo'}
      />
    )

    expect(
      screen.getByRole('img', { name: 'Prévisualisation de la vidéo' })
    ).toHaveAccessibleDescription(
      'Description textuelle de la vidéo : Description de la vidéo'
    )
    expect(screen.getByText('Ma super vidéo')).toBeInTheDocument()
    expect(screen.getByText('3 min')).toBeInTheDocument()
    expect(
      screen.getByText(/Description de la vidéo/).closest('figcaption')
    ).toBeInTheDocument()
    expect(document.querySelectorAll('figure')).toHaveLength(1)
  })

  it('toggles between truncated and full description', async () => {
    const longDescription = `${'a'.repeat(400)}FIN`
    renderWithProviders(
      <VideoPreview
        videoThumbnailUrl="http://youtube.image.com"
        videoDescription={longDescription}
      />
    )

    expect(screen.queryByText(/FIN/)).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Voir plus' }))
    expect(screen.getByText(/FIN/)).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Voir moins' }))
    expect(screen.queryByText(/FIN/)).not.toBeInTheDocument()
  })

  it('does not render the toggle button when description is short', () => {
    renderWithProviders(
      <VideoPreview
        videoThumbnailUrl="http://youtube.image.com"
        videoDescription="Courte description"
      />
    )

    expect(
      screen.queryByRole('button', { name: 'Voir plus' })
    ).not.toBeInTheDocument()
  })

  it('announces the video preview label when its thumbnail fails to load', () => {
    renderWithProviders(
      <VideoPreview videoThumbnailUrl="http://youtube.image.com" />
    )

    fireEvent.error(
      screen.getByRole('img', { name: 'Prévisualisation de la vidéo' })
    )

    expect(
      screen.getByRole('img', {
        name: 'Prévisualisation de la vidéo. Aperçu vidéo corrompu, veuillez ajouter une nouvelle vidéo',
      })
    ).toBeInTheDocument()
  })
})
