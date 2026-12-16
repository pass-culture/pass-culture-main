import type React from 'react'
import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
} from 'react'
import { useSearchParams } from 'react-router'

import {
  type ActivityNotOpenToPublic,
  type ActivityOpenToPublic,
  type EligibilityDocument,
  Target,
  TargetAudience,
  type UploadEligibiliyDocumentsPayload,
} from '@/apiClient/v1'
import { noop } from '@/commons/utils/noop'
import {
  resetSimulatorStorage,
  tryRestoreOpenToPublicFromStorage,
  tryRestoreActivityFromStorage as tryRestoreSimulatorActivityFromStorage,
  tryRestoreSiretFromStorage,
  tryRestoreTargetAudienceFromStorage,
} from '@/pages/Simulator/storage'

import type { ActivityFormValues } from './Activity/ActivityForm'
import type { OffererAuthenticationFormValues } from './Authentication/OffererAuthenticationForm'
import {
  DEFAULT_ACTIVITY_VALUES,
  DEFAULT_ADDRESS_FORM_VALUES,
  DEFAULT_DOCUMENTS_PAYLOAD,
  DEFAULT_OFFERER_FORM_VALUES,
} from './constants'
import {
  cleanActivityStorage,
  cleanInitialAddressStorage,
  cleanOffererStorage,
  saveActivityToStorage,
  saveInitialAddressToStorage,
  saveOffererToStorage,
  tryRestoreActivityFromStorage,
  tryRestoreInitialAddressFromStorage,
  tryRestoreOffererFromStorage,
} from './storage'
import type { Address } from './types'

export interface Offerer
  extends Omit<
    OffererAuthenticationFormValues,
    'addressAutocomplete' | 'search-addressAutocomplete'
  > {
  createVenueWithoutSiret?: boolean
  hasVenueWithSiret: boolean
  isOpenToPublic?: string
  apeCode?: string
  siren?: string | null
  isDiffusible: boolean
  name?: string
}

export interface InitialAddress extends Address {
  addressAutocomplete: string
  'search-addressAutocomplete': string
}

export interface ActivityContext
  extends Omit<ActivityFormValues, 'targetCustomer' | 'socialUrls'> {
  socialUrls: string[]
  targetCustomer: Target | undefined | null
}

export interface SignupJourneyContextValues {
  initialAddress: InitialAddress | null
  activity: ActivityContext | null
  offerer: Offerer | null
  documentsPayload: Omit<UploadEligibiliyDocumentsPayload, 'venueId'>
  setActivity: (activityFormValues: ActivityContext | null) => void
  setOfferer: (offererFormValues: Offerer | null) => void
  setInitialAddress: (address: InitialAddress | null) => void
  addFiles: (files: File[], document: EligibilityDocument) => void
}

export const SignupJourneyContext = createContext<SignupJourneyContextValues>({
  initialAddress: null,
  activity: null,
  offerer: null,
  documentsPayload: DEFAULT_DOCUMENTS_PAYLOAD,
  setActivity: () => noop,
  setOfferer: () => noop,
  setInitialAddress: () => noop,
  addFiles: () => noop,
})

export const useSignupJourneyContext = () => {
  return useContext(SignupJourneyContext)
}

interface SignupJourneyContextProviderProps {
  children: React.ReactNode
}

// TODO(mdesquilbet, 07-08-2026): use the same enum in simulator and signup journey
const targetAudiencesToTarget = (audiences: TargetAudience[]): Target => {
  const hasCollective = audiences.includes(TargetAudience.COLLECTIVE)
  const hasIndividual = audiences.includes(TargetAudience.INDIVIDUAL)

  if (hasCollective && hasIndividual) return Target.INDIVIDUAL_AND_EDUCATIONAL
  if (hasCollective) return Target.EDUCATIONAL
  return Target.INDIVIDUAL
}

const simulatorAudiencesToTarget = (
  audiences: Partial<Record<'individual' | 'collective', boolean | undefined>>
): Target => {
  if (audiences.collective && audiences.individual)
    return Target.INDIVIDUAL_AND_EDUCATIONAL
  if (audiences.collective) return Target.EDUCATIONAL
  return Target.INDIVIDUAL
}

function computeInitialContext(searchParams: URLSearchParams): {
  activity: ActivityContext
  offerer: Offerer
  address: InitialAddress
} {
  const urlActivity = searchParams.get('activity') as
    | ActivityOpenToPublic
    | ActivityNotOpenToPublic
    | null
  const urlTargets = searchParams.getAll('targets') as TargetAudience[]
  const urlSiret = searchParams.get('siret')
  const urlIsOpenToPublic = searchParams.get('isOpenToPublic')
  const simulatorSiret = tryRestoreSiretFromStorage(noop)

  if (urlSiret || simulatorSiret) {
    const simulatorActivity = tryRestoreSimulatorActivityFromStorage(noop)
    const simulatorTargets = tryRestoreTargetAudienceFromStorage(noop)
    const simulatorIsOpenToPublic = tryRestoreOpenToPublicFromStorage(noop)

    // Data from url prevails upon localstorage simulator data
    const activity = {
      ...DEFAULT_ACTIVITY_VALUES,
      ...(simulatorActivity && { activity: simulatorActivity }),
      ...(simulatorTargets && {
        targetCustomer: simulatorAudiencesToTarget(simulatorTargets),
      }),
      ...(urlActivity && { activity: urlActivity }),
      ...(urlTargets.length && {
        targetCustomer: targetAudiencesToTarget(urlTargets),
      }),
    }
    const offerer = {
      ...DEFAULT_OFFERER_FORM_VALUES,
      ...(simulatorSiret && { siret: simulatorSiret }),
      ...(simulatorIsOpenToPublic && {
        isOpenToPublic: simulatorIsOpenToPublic,
      }),
      ...(urlSiret && { siret: urlSiret }),
      ...(urlIsOpenToPublic && { isOpenToPublic: urlIsOpenToPublic }),
    }
    saveActivityToStorage(activity)
    saveOffererToStorage(offerer)
    cleanInitialAddressStorage()
    resetSimulatorStorage()

    return {
      activity,
      offerer,
      address: DEFAULT_ADDRESS_FORM_VALUES,
    }
  }

  try {
    const activity = tryRestoreActivityFromStorage(noop)
    const offerer = tryRestoreOffererFromStorage(noop)
    let address: InitialAddress
    try {
      address = tryRestoreInitialAddressFromStorage(noop)
    } catch {
      address = DEFAULT_ADDRESS_FORM_VALUES
    }
    return { activity, offerer, address }
  } catch {
    return {
      activity: DEFAULT_ACTIVITY_VALUES,
      offerer: DEFAULT_OFFERER_FORM_VALUES,
      address: DEFAULT_ADDRESS_FORM_VALUES,
    }
  }
}

export function SignupJourneyContextProvider({
  children,
}: Readonly<SignupJourneyContextProviderProps>) {
  const [searchParams, _setSearchParams] = useSearchParams()

  const [initialValues] = useState(() => computeInitialContext(searchParams))
  const [activity, setActivity] = useState<ActivityContext | null>(
    initialValues.activity
  )

  const [documentsPayload, setDocumentsPayload] = useState<
    Omit<UploadEligibiliyDocumentsPayload, 'venueId'>
  >(DEFAULT_DOCUMENTS_PAYLOAD)

  const [offerer, setOfferer] = useState<Offerer | null>(initialValues.offerer)

  const setOffererExposed = useCallback((newOfferer: Offerer | null) => {
    if (!newOfferer) {
      cleanOffererStorage()
    } else {
      saveOffererToStorage(newOfferer)
    }

    setOfferer(newOfferer)
  }, [])

  const [initialAddress, setInitialAddress] = useState<InitialAddress | null>(
    initialValues.address
  )

  const setInitialAddressExposed = useCallback(
    (newInitialAddress: InitialAddress | null) => {
      if (!newInitialAddress) {
        cleanInitialAddressStorage()
      } else {
        saveInitialAddressToStorage(newInitialAddress)
      }

      setInitialAddress(newInitialAddress)
    },
    []
  )

  const setActivityExposed = useCallback(
    (newActivity: ActivityContext | null) => {
      if (!newActivity) {
        cleanActivityStorage()
      } else {
        saveActivityToStorage(newActivity)
      }

      setActivity(newActivity)
    },
    []
  )

  const addFiles = useCallback(
    (files: File[], document: EligibilityDocument) => {
      setDocumentsPayload((previousDocPayload) => ({
        ...previousDocPayload,
        documentTypes: [
          ...previousDocPayload.documentTypes,
          ...new Array(files.length).fill(document),
        ],
        files: [...previousDocPayload.files, ...files],
      }))
    },
    []
  )

  const contextValue = useMemo(
    () => ({
      activity,
      offerer,
      setActivity: setActivityExposed,
      setOfferer: setOffererExposed,
      initialAddress,
      setInitialAddress: setInitialAddressExposed,
      addFiles,
      documentsPayload,
    }),
    [
      activity,
      documentsPayload,
      addFiles,
      setActivityExposed,
      setOffererExposed,
      offerer,
      initialAddress,
      setInitialAddressExposed,
    ]
  )

  return (
    <SignupJourneyContext.Provider value={contextValue}>
      {children}
    </SignupJourneyContext.Provider>
  )
}
