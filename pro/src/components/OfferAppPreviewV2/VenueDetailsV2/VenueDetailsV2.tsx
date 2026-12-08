import type {
  LocationResponseModel,
  LocationResponseModelV2,
} from '@/apiClient/v1'
import { computeAddressDisplayName } from '@/commons/format/venuesService'
import { Icon } from '@/design-system/Button/components/Icon/Icon'
import fullLocationIcon from '@/icons/full-location.svg'
import strokeDeviceIcon from '@/icons/stroke-device.svg'

import style from './VenueDetailsV2.module.scss'

interface VenueDetailsProps {
  address?: LocationResponseModel | LocationResponseModelV2 | null
  offerUrl: string | null
  isDigital: boolean
  partnerName: string
}

export const VenueDetailsV2 = ({
  address,
  offerUrl,
  isDigital,
  partnerName,
}: VenueDetailsProps): JSX.Element => {
  function computeAddress() {
    let venueAddressString = '-'
    let label = partnerName

    if (address) {
      const { street, postalCode, city } = address

      label = address.label || partnerName

      venueAddressString = computeAddressDisplayName(
        {
          street,
          postalCode: postalCode || '',
          city: city || '',
        },
        false
      )
    }
    return { label, venueAddressString }
  }

  const { label, venueAddressString } = computeAddress()

  return (
    <div className={style['section']}>
      <Icon
        className={style['icon']}
        icon={isDigital ? strokeDeviceIcon : fullLocationIcon}
      />
      <div>
        <p>{isDigital ? 'En ligne' : label}</p>
        <p className={style['text']}>
          {isDigital ? offerUrl : venueAddressString}
        </p>
      </div>
    </div>
  )
}
