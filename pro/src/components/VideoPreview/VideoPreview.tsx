import { useId, useState } from 'react'

import { ImagePlaceholder } from '@/components/SafeImage/ImagePlaceholder/ImagePlaceholder'
import { SafeImage } from '@/components/SafeImage/SafeImage'
import { Button } from '@/design-system/Button/Button'
import {
  ButtonColor,
  ButtonVariant,
  IconPositionEnum,
} from '@/design-system/Button/types'
import { Tag } from '@/design-system/Tag/Tag'
import fullDownIcon from '@/icons/full-down.svg'
import fullUpIcon from '@/icons/full-up.svg'

import styles from './VideoPreview.module.scss'

function getDurationInMinutes(videoDuration: number) {
  return Math.round(videoDuration / 60).toLocaleString('fr-FR', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 1,
  })
}

const DESCRIPTION_MAX_LENGTH = 400

type VideoPreviewProps = {
  videoDuration?: number | null
  videoTitle?: string | null
  videoThumbnailUrl: string
  videoDescription?: string | null
}

export const VideoPreview = ({
  videoDuration,
  videoTitle,
  videoThumbnailUrl,
  videoDescription,
}: VideoPreviewProps) => {
  const previewId = useId()
  const previewTextId = useId()
  const [isExpanded, setIsExpanded] = useState(false)

  const isTruncatable =
    !!videoDescription && videoDescription.length > DESCRIPTION_MAX_LENGTH
  const displayedDescription =
    isTruncatable && !isExpanded
      ? `${videoDescription.slice(0, DESCRIPTION_MAX_LENGTH)}...`
      : videoDescription

  return (
    <figure className={styles['video-figure']}>
      <div className={styles['video-preview']}>
        <SafeImage
          ariaDescribedBy={previewId}
          alt="Prévisualisation de la vidéo"
          className={styles['video-image']}
          src={videoThumbnailUrl}
          placeholder={
            <ImagePlaceholder isVideo alt="Prévisualisation de la vidéo" />
          }
        />
        <span className={styles['video-duration']}>
          <Tag label={`${getDurationInMinutes(videoDuration ?? 0)} min`} />
        </span>
        <p className={styles['video-title']}>{videoTitle}</p>
      </div>
      {videoDescription && (
        <figcaption id={previewId} className={styles['video-description']}>
          <strong>Description textuelle de la vidéo :</strong>{' '}
          <p id={previewTextId} className={styles['video-description-text']}>
            {displayedDescription || 'Aucune description textuelle renseignée'}
          </p>
          {isTruncatable && (
            <>
              {' '}
              <Button
                label={isExpanded ? 'Voir moins' : 'Voir plus'}
                variant={ButtonVariant.TERTIARY}
                color={ButtonColor.NEUTRAL}
                iconPosition={IconPositionEnum.RIGHT}
                aria-expanded={isExpanded}
                aria-controls={previewTextId}
                icon={isExpanded ? fullUpIcon : fullDownIcon}
                onClick={() => setIsExpanded((prev) => !prev)}
              />
            </>
          )}
        </figcaption>
      )}
    </figure>
  )
}
