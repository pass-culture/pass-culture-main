import useSWRImmutable from 'swr/immutable'

import { api } from '@/apiClient/api'
import type { FormatEnum, NatureEnum } from '@/apiClient/v1'
import { GET_NFD_QUERY_KEY } from '@/commons/config/swrQueryKeys'

export const useNatureFormatLabels = (
  nature: NatureEnum | null,
  format: FormatEnum | null
) => {
  const { data, error, isLoading } = useSWRImmutable(
    nature && format ? [GET_NFD_QUERY_KEY] : null,
    () => api.getNatureFormatDomain()
  )

  const natureData = data?.find((item) => item.nature === nature)
  const formatData = natureData?.formats.find((item) => item.format === format)

  return {
    natureLabel: natureData?.label,
    formatLabel: formatData?.label,
    isLoading,
    error,
  }
}
