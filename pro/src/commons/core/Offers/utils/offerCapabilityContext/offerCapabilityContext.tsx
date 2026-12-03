import { createContext, type ReactNode, useContext } from 'react'

import type { FieldEnum } from '@/apiClient/v1'

const CapabilityContext = createContext<FieldEnum[]>([])

export const OfferCapabilityProvider = ({
  capabilities,
  children,
}: {
  capabilities: FieldEnum[]
  children: ReactNode
}) => (
  <CapabilityContext.Provider value={capabilities}>
    {children}
  </CapabilityContext.Provider>
)

export const HasCapability = ({
  name,
  children,
}: {
  name: FieldEnum
  children: ReactNode
}) => {
  const capabilities = useContext(CapabilityContext)

  if (!capabilities.includes(name)) {
    return null
  }

  return <>{children}</>
}
