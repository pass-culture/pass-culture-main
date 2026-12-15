import { useRef, useState } from 'react'
import { SvgIcon } from 'ui-kit/SvgIcon/SvgIcon'

import { useAnalytics } from '@/app/App/analytics/firebase'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import { Banner } from '@/design-system/Banner/Banner'
import { Button } from '@/design-system/Button/Button'
import { ButtonColor, ButtonVariant } from '@/design-system/Button/types'
import { Checkbox } from '@/design-system/Checkbox/Checkbox'
import { DetailedModal } from '@/design-system/DetailedModal/DetailedModal'
import { TextInput } from '@/design-system/TextInput/TextInput'
import { useVideoUploaderContext } from '@/pages/IndividualOffer/IndividualOfferMedia/commons/context/VideoUploaderContext/VideoUploaderContext'
import { getUrlYoutubeError } from '@/pages/IndividualOffer/IndividualOfferMedia/commons/getUrlYoutubeError'
import { TextArea } from '@/ui-kit/form/TextArea/TextArea'

import youtubeLogo from './assets/youtube-logo.svg'
import styles from './ModalVideo.module.scss'

interface ModalVideoProps {
  isOpen: boolean
  onClose: () => void
  editVideoRef: React.RefObject<HTMLElement | null>
  addVideoRef: React.RefObject<HTMLElement | null>
}

export const ModalVideo = ({
  isOpen,
  onClose,
  editVideoRef,
  addVideoRef,
}: ModalVideoProps): JSX.Element | null => {
  const [error, setError] = useState<string>()
  const [descriptionError, setDescriptionError] = useState<string>()
  const descriptionRef = useRef<HTMLTextAreaElement>(null)
  const { videoUrl, videoData, onVideoUpload, offerId, videoDescription } =
    useVideoUploaderContext()
  const [draftVideoUrl, setDraftVideoUrl] = useState(videoUrl)
  const [draftVideoDescription, setDraftVideoDescription] =
    useState(videoDescription)
  const [isInformative, setIsInformative] = useState(Boolean(videoDescription))
  const { logEvent } = useAnalytics()

  const handleClose = () => {
    setDraftVideoUrl(videoUrl)
    setDraftVideoDescription(videoDescription)
    setIsInformative(Boolean(videoDescription))
    setError(undefined)
    setDescriptionError(undefined)
    onClose()
  }

  return (
    <DetailedModal
      isOpen={isOpen}
      onClose={handleClose}
      title={`Ajouter une vidéo`}
      primaryAction={
        <Button
          onClick={async () => {
            const isDescriptionValid =
              !isInformative || draftVideoDescription.trim().length > 0
            if (!isDescriptionValid) {
              setDescriptionError(
                'Veuillez renseigner une description textuelle.'
              )
              descriptionRef.current?.focus()
              return
            }
            setDescriptionError(undefined)
            const videoUrlError = getUrlYoutubeError(draftVideoUrl)
            if (videoUrlError) {
              setError(videoUrlError)
              return
            }
            setError(undefined)
            await onVideoUpload({
              videoUrl: draftVideoUrl,
              videoDescription: draftVideoDescription,
              onSuccess: () => {
                setError(undefined)
                onClose()
              },
              onError: setError,
            })
          }}
          label="Ajouter"
        />
      }
      secondaryAction={
        <Button
          variant={ButtonVariant.SECONDARY}
          color={ButtonColor.NEUTRAL}
          onClick={handleClose}
          label="Annuler"
        />
      }
      isFooterFixed
      refToFocusOnClose={
        videoData?.videoThumbnailUrl ? editVideoRef : addVideoRef
      }
    >
      <div className={styles['modal-video']}>
        <div className={styles['modal-video-content']}>
          <SvgIcon
            alt=""
            aria-hidden
            width="70"
            viewBox="0 0 70 17"
            src={youtubeLogo}
          />
          <TextInput
            name="videoUrl"
            label="Lien URL Youtube"
            description="Format : https://www.youtube.com/watch?v=0R5PZxOgoz8"
            error={error}
            value={draftVideoUrl}
            onBlur={(event) => {
              const value = event.target.value
              setError(getUrlYoutubeError(value))
              if (value && getUrlYoutubeError(value)) {
                logEvent(Events.OFFER_FORM_VIDEO_URL_ERROR, {
                  offerId: offerId,
                  videoUrl: value,
                })
              }
            }}
            onChange={(event) => {
              setDraftVideoUrl(event.target.value)
            }}
          />
          <div className={styles['video-description']}>
            <Banner title="Assurez-vous que les sous-titres soient soient présents et pertinents avant d’ajouter la vidéo." />
            <Checkbox
              label="Ajouter une description textuelle détaillée"
              description="Permet aux personnes malvoyantes de prendre connaissance du contexte de la vidéo sous forme de texte."
              variant="detailed"
              checked={isInformative}
              onChange={(e) => {
                setIsInformative(e.target.checked)
                setDescriptionError(undefined)
                if (!e.target.checked) {
                  setDraftVideoDescription('')
                }
              }}
              collapsed={
                <TextArea
                  label="Description textuelle pour les malvoyants"
                  description="Utilisez des hashtags pour ajouter un titre : # exemple et des tirets du milieu pour créer une liste : - exemple."
                  maxLength={3000}
                  onChange={(e) => {
                    setDraftVideoDescription(e.target.value)
                    if (e.target.value.trim()) {
                      setDescriptionError(undefined)
                    }
                  }}
                  value={draftVideoDescription}
                  ref={descriptionRef}
                  name="alternativeText"
                  required
                  error={descriptionError}
                />
              }
            />
          </div>
        </div>
      </div>
    </DetailedModal>
  )
}
