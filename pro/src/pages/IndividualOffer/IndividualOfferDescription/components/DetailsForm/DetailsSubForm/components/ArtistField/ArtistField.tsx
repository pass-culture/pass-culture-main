import { type UseFieldArrayReturn, useFormContext } from 'react-hook-form'

import { api } from '@/apiClient/api'
import { type ArtistResponseModel, ArtistType } from '@/apiClient/v1'
import { assertOrFrontendError } from '@/commons/errors/assertOrFrontendError'
import { resizeImageURL } from '@/commons/utils/resizeImageURL'
import { truncateAtWord } from '@/commons/utils/string'
import { Button } from '@/design-system/Button/Button'
import { ButtonColor, ButtonVariant } from '@/design-system/Button/types'
import fullMoreIcon from '@/icons/full-more.svg'
import fullTrashIcon from '@/icons/full-trash.svg'
import { ApiSelect } from '@/ui-kit/form/ApiSelect/ApiSelect'

import type { DescriptionFormValues } from '../../../../../../../IndividualOfferV2/IndividualOfferV2Description/utils/validationSchemaV2'
import type { DetailsFormValues } from '../../../validationSchema'
import styles from './ArtistField.module.scss'
import avatarPlaceholder from './assets/avatar_placeholder.png'

const ARTIST_TYPE_LABELS: Record<ArtistType, string> = {
  [ArtistType.ADAPTER]: 'Adaptateur',
  [ArtistType.AFTERWORD_AUTHOR]: 'Postface',
  [ArtistType.AUTHOR]: 'Auteur',
  [ArtistType.CARTOGRAPHER]: 'Cartographe',
  [ArtistType.CO_AUTHOR]: 'Co-auteur',
  [ArtistType.COLLECTION_DIRECTOR]: 'Directeur de collection',
  [ArtistType.COMIC_ARTIST]: 'Dessinateur',
  [ArtistType.CREATOR]: 'Créateur',
  [ArtistType.EDITORIAL_COORDINATOR]: 'Coordinateur éditorial',
  [ArtistType.FILM_ACTOR]: 'Acteur',
  [ArtistType.FILM_DIRECTOR]: 'Réalisateur',
  [ArtistType.FOREWORD_AUTHOR]: 'Avant-propos',
  [ArtistType.ILLUSTRATOR]: 'Illustrateur',
  [ArtistType.INTRODUCTION_AUTHOR]: 'Introduction',
  [ArtistType.MAIN_SUBJECT]: 'Sujet principal',
  [ArtistType.NARRATOR]: 'Narrateur',
  [ArtistType.ORIGINAL_AUTHOR]: 'Auteur original',
  [ArtistType.PERFORMER]: 'Interprète',
  [ArtistType.PHOTOGRAPHER]: 'Photographe',
  [ArtistType.POSTHUMOUS_COMPLETER]: 'Achevé à titre posthume par',
  [ArtistType.PREFACE_AUTHOR]: 'Préface',
  [ArtistType.REVISED_TRANSLATOR]: 'Traduction révisée par',
  [ArtistType.SCRIPTWRITER]: 'Scénariste',
  [ArtistType.STAGE_DIRECTOR]: 'Metteur en scène',
  [ArtistType.THESIS_DIRECTOR]: 'Directeur de thèse',
  [ArtistType.TRANSLATOR]: 'Traducteur',
  [ArtistType.VOLUME_EDITOR]: 'Éditeur du volume',
}

const ARTIST_THUMB_WIDTH = 44
const ARTIST_DESCRIPTION_MAX_LENGTH = 30

type ArtistOption = ArtistResponseModel & { value: string; label: string }

type ArtistFieldProps = {
  readOnly: boolean
  artistType: ArtistType
} & (
  | {
      /**
       * Use fieldArrayV2 for new form (TODO (cmoinier) remove this switch type once NFD is ready)
       */
      fieldArray: UseFieldArrayReturn<
        DetailsFormValues,
        'artistOfferLinks',
        'id'
      >
      fieldArrayV2?: never
    }
  | {
      fieldArray?: never
      fieldArrayV2: UseFieldArrayReturn<
        DescriptionFormValues,
        'artistOfferLinks',
        'id'
      >
    }
)

export function ArtistField({
  readOnly,
  artistType,
  fieldArray,
  fieldArrayV2,
}: Readonly<ArtistFieldProps>) {
  const {
    setValue,
    watch,
    setFocus,
    formState: { errors },
  } = useFormContext<DetailsFormValues>()

  const { fields, append, remove } = fieldArray || fieldArrayV2

  const fieldsForType = fields
    .map((field, index) => ({ field, index }))
    .filter(({ field }) => field.artistType === artistType)

  const removeEntry = (indexToRemove: number) => {
    assertOrFrontendError(
      fieldsForType.length > 1,
      '`removeEntry` should not be called when there is only one entry of this type.'
    )

    const currentPosInType = fieldsForType.findIndex(
      ({ index }) => index === indexToRemove
    )

    remove(indexToRemove)

    if (currentPosInType > 0) {
      const prevFieldInType = fieldsForType[currentPosInType - 1]
      setFocus(`artistOfferLinks.${prevFieldInType.index}.artistName`)
    } else {
      const nextFieldInType = fieldsForType[1]
      setFocus(`artistOfferLinks.${nextFieldInType.index - 1}.artistName`)
    }
  }

  return (
    <>
      {fieldsForType.map(({ field, index }) => {
        const name = `artistOfferLinks.${index}`
        const artistName = watch(`artistOfferLinks.${index}.artistName`)
        const isTrashDisabled =
          fieldsForType.length === 1 && !artistName?.trim()

        return (
          <div key={field.id} className={styles.row}>
            <div className={styles.select}>
              <ApiSelect<ArtistOption>
                name={name}
                label={ARTIST_TYPE_LABELS[artistType]}
                onSelect={(artist: ArtistOption | undefined) => {
                  if (artist) {
                    setValue(
                      `artistOfferLinks.${index}`,
                      {
                        artistId: artist.id,
                        artistName: artist.name,
                        artistType,
                      },
                      { shouldValidate: true, shouldDirty: true }
                    )
                  }
                }}
                onCreate={(artistName) => {
                  setValue(
                    `artistOfferLinks.${index}`,
                    {
                      artistId: null,
                      artistName: artistName,
                      artistType,
                    },
                    { shouldValidate: true }
                  )
                }}
                onReset={() => {
                  setValue(
                    `artistOfferLinks.${index}`,
                    { artistId: null, artistName: '', artistType },
                    { shouldValidate: true }
                  )
                }}
                searchApi={async (searchText) => {
                  const artists = await api.getArtists({
                    query: { search: searchText },
                  })

                  return artists.map((artist) => ({
                    ...artist,
                    value: artist.id,
                    label: artist.name,
                    description: artist.description
                      ? truncateAtWord(
                          artist.description,
                          ARTIST_DESCRIPTION_MAX_LENGTH
                        )
                      : null,
                    thumbUrl: artist.thumbUrl
                      ? resizeImageURL({
                          imageURL: artist.thumbUrl,
                          width: ARTIST_THUMB_WIDTH,
                        })
                      : null,
                  }))
                }}
                error={errors?.artistOfferLinks?.[index]?.artistName?.message}
                minSearchLength={2}
                disabled={readOnly}
                required={false}
                thumbPlaceholder={avatarPlaceholder}
                value={artistName}
              />
            </div>

            {!readOnly && fieldsForType.length > 1 && (
              <div className={styles['button-action']}>
                <Button
                  variant={ButtonVariant.SECONDARY}
                  color={ButtonColor.NEUTRAL}
                  icon={fullTrashIcon}
                  iconAlt={'Supprimer ce champ'}
                  onClick={() => removeEntry(index)}
                  disabled={isTrashDisabled}
                />
              </div>
            )}
          </div>
        )
      })}
      {!readOnly && (
        <Button
          variant={ButtonVariant.TERTIARY}
          icon={fullMoreIcon}
          color={ButtonColor.NEUTRAL}
          label={`Ajouter un ${ARTIST_TYPE_LABELS[artistType].toLowerCase()}`}
          onClick={() =>
            append(
              { artistId: null, artistName: '', artistType },
              { shouldFocus: true }
            )
          }
        />
      )}
    </>
  )
}
