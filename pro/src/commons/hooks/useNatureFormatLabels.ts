import useSWR from 'swr'

import { api } from '@/apiClient/api'
import type { FormatEnum, NatureEnum } from '@/apiClient/v1'
import { GET_NFD_QUERY_KEY } from '@/commons/config/swrQueryKeys'

export const useNatureFormatLabels = (
  nature: NatureEnum | null | undefined,
  format: FormatEnum | null | undefined
) => {
  const { data, error, isLoading } = useSWR([GET_NFD_QUERY_KEY], () =>
    api.getNatureFormatDomain()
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
