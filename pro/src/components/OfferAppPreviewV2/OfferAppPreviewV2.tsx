import { useId } from 'react'

import {
  FieldEnum,
  type GetIndividualOfferResponseModelV2,
  type GetOfferStockResponseModel,
} from '@/apiClient/v1'
import { getIndividualOfferImage } from '@/commons/core/Offers/utils/getIndividualOfferImage'
import { useIsCaledonian } from '@/commons/hooks/useIsCaledonian'
import { useNatureFormatLabels } from '@/commons/hooks/useNatureFormatLabels'
import {
  convertEuroToPacificFranc,
  formatPacificFranc,
} from '@/commons/utils/convertEuroToPacificFranc'
import { formatPrice } from '@/commons/utils/formatPrice'
import { truncateAtWord } from '@/commons/utils/string'
import { Markdown } from '@/components/Markdown/Markdown'
import { ImagePlaceholder } from '@/components/SafeImage/ImagePlaceholder/ImagePlaceholder'
import { SafeImage } from '@/components/SafeImage/SafeImage'
import { Separator } from '@/design-system/Separator/Separator'
import { Tag } from '@/design-system/Tag/Tag'
import strokeNoImageIcon from '@/icons/stroke-no-image.svg'
import { SvgIcon } from '@/ui-kit/SvgIcon/SvgIcon'

import style from './OfferAppPreviewV2.module.scss'
import { VenueDetailsV2 } from './VenueDetailsV2/VenueDetailsV2'

interface OfferAppPreviewProps {
  offer: GetIndividualOfferResponseModelV2
  musicType?: string
  stocks?: GetOfferStockResponseModel
}

export const OfferAppPreviewV2 = ({
  offer,
  musicType,
  stocks,
}: OfferAppPreviewProps): JSX.Element => {
  const image = getIndividualOfferImage(offer)
  const imageCreditId = useId()
  const { formatLabel } = useNatureFormatLabels(offer.nature, offer.format)
  const isCaledonian = useIsCaledonian()
  const formatPriceByRegion = (price: number) =>
    isCaledonian
      ? formatPacificFranc(convertEuroToPacificFranc(price))
      : formatPrice(price)
  const computePriceLabel = (): string | null => {
    if (!stocks?.price && stocks?.price !== 0) return '-'

    if (stocks?.price === 0) {
      return 'Gratuit'
    }
    return `${formatPriceByRegion(stocks?.price)}`
  }
  const priceLabel = computePriceLabel()

  const isOfferDigital =
    offer.capabilities.includes(FieldEnum.DIGITAL_COMPULSORY) ||
    offer.capabilities.includes(FieldEnum.OFFER_URL)

  return (
    <div className={style['offer-preview-container']}>
      {image?.url ? (
        <div className={style['offer-img-container']}>
          <figure className={style['offer-figure']}>
            <SafeImage
              className={style['offer-img']}
              src={image.url}
              alt={image.alternativeText || 'Illustration de l’offre'}
              ariaDescribedBy={image.credit ? imageCreditId : undefined}
              placeholder={<ImagePlaceholder alt="" />}
            />
            {image.credit ? (
              <figcaption id={imageCreditId}>
                <p className={style['image-credit-text']}>
                  Crédit image :{' '}
                  <span aria-hidden="true">
                    {truncateAtWord(image.credit, 50)}
                  </span>
                  <span className={style['visually-hidden']}>
                    {image.credit}
                  </span>
                </p>
              </figcaption>
            ) : null}
          </figure>
        </div>
      ) : (
        <div className={style['offer-img-container-placeholder']}>
          <div className={style['offer-figure-placeholder']} aria-hidden>
            <SvgIcon src={strokeNoImageIcon} alt="" width="48" />
            <p>Pas d’image</p>
          </div>
        </div>
      )}

      <div className={style['offer-data-container']}>
        <div className={style['offer-tags']}>
          <Tag label={formatLabel} />
          {offer.capabilities.includes(FieldEnum.GENRE_MUSIC) && (
            <Tag label={musicType} />
          )}
        </div>
        {offer.name && (
          <p className={style['offer-title']}>
            {truncateAtWord(offer.name, 90)}
          </p>
        )}
        <p className={style['offer-price']}>{priceLabel}</p>
        <Separator className={style['separator']} />
        <VenueDetailsV2
          address={offer.location}
          isDigital={isOfferDigital}
          offerUrl={offer.url}
          partnerName={offer.venue.name}
        />
        {offer.description && (
          <>
            <Separator className={style['separator']} />
            <div className={style['offer-related']}>
              <p className={style['offer-title']}>À propos</p>
              <div className={style['offer-description']}>
                <p>Description :</p>
                <Markdown
                  markdownText={offer.description}
                  maxLength={200}
                  croppedTextEnding={
                    '<b aria-hidden="true"> Afficher plus...</b>'
                  }
                />
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
