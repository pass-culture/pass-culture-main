import { useIndividualOfferContext } from '@/commons/context/IndividualOfferContext/IndividualOfferContext'
import { useAppSelector } from '@/commons/hooks/useAppSelector'
import { useNatureFormatLabels } from '@/commons/hooks/useNatureFormatLabels'
import { Tag } from '@/design-system/Tag/Tag'

export const NatureFormatTag = () => {
  const { offer } = useIndividualOfferContext()
  const nfd = useAppSelector((state) => state.nfd)
  const { nature, format } = offer ?? nfd
  const { natureLabel, formatLabel } = useNatureFormatLabels(nature, format)

  if (!natureLabel || !formatLabel) {
    return null
  }

  return <Tag label={`${natureLabel} / ${formatLabel}`} />
}
