import { type APIRequestContext, expect } from '@playwright/test'

import { setFeatureFlags } from '../helpers/features'
import { createRegularOnboardedProUser } from '../helpers/sandbox'
import { test as base } from './common'

export const test = base.extend<{
  callSandbox: (ctx: APIRequestContext) => Promise<any>
}>({
  // biome-ignore lint/correctness/noUnusedFunctionParameters: Needed by Playwright
  callSandbox: async ({ browser }, use) => {
    const callSandbox = async (ctx: APIRequestContext): Promise<any> => {
      const userData = await createRegularOnboardedProUser(ctx)
      await setFeatureFlags(ctx, [{ name: 'WIP_NFD', isActive: true }])

      return userData
    }

    await use(callSandbox)
  },
})

export { expect }
