import { renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { SWRConfig } from 'swr'

import { api } from '@/apiClient/api'
import { FormatEnum, NatureEnum } from '@/apiClient/v1'
import { useNatureFormatLabels } from '@/commons/hooks/useNatureFormatLabels'

const natures = [
  {
    nature: NatureEnum.BIEN,
    label: 'Bien',
    formats: [
      {
        format: FormatEnum.INSTRUMENT_DE_MUSIQUE,
        label: 'Instrument et matériel de musique',
        domains: [],
      },
    ],
  },
  {
    nature: NatureEnum.EVENEMENT,
    label: 'Événement',
    formats: [{ format: FormatEnum.CONCERT, label: 'Concert', domains: [] }],
  },
]

const wrapper = ({ children }: { children: ReactNode }) => (
  <SWRConfig value={{ provider: () => new Map(), shouldRetryOnError: false }}>
    {children}
  </SWRConfig>
)

describe('useNatureFormatLabels', () => {
  beforeEach(() => {
    vi.spyOn(api, 'getNatureFormatDomain').mockResolvedValue(natures)
  })

  it('returns labels for the selected nature and format', async () => {
    const { result } = renderHook(
      () =>
        useNatureFormatLabels(
          NatureEnum.BIEN,
          FormatEnum.INSTRUMENT_DE_MUSIQUE
        ),
      { wrapper }
    )

    await waitFor(() => expect(result.current.isLoading).toBe(false))
    expect(result.current.natureLabel).toBe('Bien')
    expect(result.current.formatLabel).toBe('Instrument et matériel de musique')
  })

  it('updates labels when the selected values change', async () => {
    const { result, rerender } = renderHook(
      ({ nature, format }) => useNatureFormatLabels(nature, format),
      {
        wrapper,
        initialProps: { nature: NatureEnum.BIEN, format: FormatEnum.CONCERT },
      }
    )

    await waitFor(() => expect(result.current.natureLabel).toBe('Bien'))
    expect(result.current.formatLabel).toBeUndefined()

    rerender({ nature: NatureEnum.EVENEMENT, format: FormatEnum.CONCERT })
    expect(result.current.natureLabel).toBe('Événement')
    expect(result.current.formatLabel).toBe('Concert')
    expect(api.getNatureFormatDomain).toHaveBeenCalledOnce()
  })

  it('returns undefined labels for missing values', async () => {
    const { result } = renderHook(() => useNatureFormatLabels(null, null), {
      wrapper,
    })

    await waitFor(() => expect(result.current.isLoading).toBe(false))
    expect(result.current.natureLabel).toBeUndefined()
    expect(result.current.formatLabel).toBeUndefined()
  })

  it('exposes loading and errors', async () => {
    const error = new Error('API error')
    vi.spyOn(api, 'getNatureFormatDomain').mockRejectedValue(error)
    const { result } = renderHook(
      () => useNatureFormatLabels(NatureEnum.BIEN, FormatEnum.CONCERT),
      { wrapper }
    )

    expect(result.current.isLoading).toBe(true)
    await waitFor(() => expect(result.current.error).toBe(error))
    expect(result.current.isLoading).toBe(false)
    expect(result.current.natureLabel).toBeUndefined()
    expect(result.current.formatLabel).toBeUndefined()
  })
})
