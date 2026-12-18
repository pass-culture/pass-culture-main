import type { Page } from '@playwright/test'

import { expect, test } from './fixtures/createIndividualOfferV2'
import { isPatchOffersResponse, isPostOfferResponse } from './helpers/requests'

const OFFER_TITLE = 'Guitare électrique'
const OFFER_DESCRIPTION = 'Une guitare électrique en parfait état'
const NATURE_FORMAT_TAG = 'Bien / Instrument et matériel de musique'

const clickSaveAndContinue = (page: Page) =>
  page.getByRole('button', { name: 'Enregistrer et continuer' }).click()

const expectSummaryPage = async (page: Page) => {
  await expect(page).toHaveURL(
    /\/offre\/individuelle\/v2\/\d+\/creation\/recapitulatif$/
  )
  await expect(
    page.getByRole('heading', { name: 'Récapitulatif', exact: true })
  ).toBeVisible()
}

test.describe('Create individual offers with nature and format (WIP_NFD)', () => {
  test.beforeEach(async ({ authenticatedPage: page }) => {
    await page.goto('/offre/individuelle/v2')
    await expect(page).toHaveURL(
      /\/offre\/individuelle\/v2\/creation\/nature-format-domaine$/
    )
  })

  test('I should be able to go through the new creation flow up to the publication step', async ({
    authenticatedPage: page,
    checkAccessibility,
  }) => {
    await expect(
      page.getByRole('heading', { name: 'Créer une offre' })
    ).toBeVisible()

    await page.getByRole('radio', { name: 'Bien', exact: true }).click()
    await page
      .getByRole('radio', { name: 'Instrument et matériel de musique' })
      .click()

    await checkAccessibility()
    await page.getByRole('button', { name: 'Étape suivante' }).click()

    await expect(page).toHaveURL(
      /\/offre\/individuelle\/v2\/creation\/description$/
    )
    await expect(page.getByText(NATURE_FORMAT_TAG)).toBeVisible()
    await page.getByLabel(/Titre du bien/).fill(OFFER_TITLE)
    await page
      .getByLabel(/Description/)
      .first()
      .fill(OFFER_DESCRIPTION)

    await checkAccessibility()
    await Promise.all([
      page.waitForResponse(isPostOfferResponse),
      clickSaveAndContinue(page),
    ])

    await expect(page).toHaveURL(
      /\/offre\/individuelle\/v2\/\d+\/creation\/tarifs-modalites$/
    )
    await expect(page.getByText(NATURE_FORMAT_TAG)).toBeVisible()
    await page
      .getByLabel(/Prix \(en €\)/)
      .first()
      .fill('12')
    await clickSaveAndContinue(page)

    await expectSummaryPage(page)
    await expect(page.getByText(NATURE_FORMAT_TAG)).toBeVisible()
    await expect(page.getByText('Nature :').locator('+ p')).toHaveText('Bien')
    await expect(page.getByText('Format :').locator('+ p')).toHaveText(
      'Instrument et matériel de musique'
    )
    await expect(page.getByText(OFFER_TITLE).first()).toBeVisible()
    await expect(page.getByText(OFFER_DESCRIPTION).first()).toBeVisible()
    const preview = page
      .getByRole('heading', { name: 'Aperçu indicatif dans l’app' })
      .locator('..')
    await expect(
      preview.getByText('Instrument et matériel de musique')
    ).toBeVisible()
    await expect(preview.getByText(OFFER_TITLE, { exact: true })).toBeVisible()
    await expect(
      preview.getByText(OFFER_DESCRIPTION, { exact: true })
    ).toBeVisible()
    await expect(preview.getByText('Pas d’image')).toBeVisible()
    await expect(
      page.getByRole('heading', { name: 'Tarifs et modalités' })
    ).toBeVisible()
    await expect(
      page.getByText('Accessibilité de votre structure')
    ).toBeVisible()
    await checkAccessibility()

    await page.getByRole('button', { name: 'Étape précédente' }).click()
    await expect(page).toHaveURL(
      /\/offre\/individuelle\/v2\/\d+\/creation\/tarifs-modalites$/
    )
    await clickSaveAndContinue(page)
    await expectSummaryPage(page)

    await page.getByRole('button', { name: 'Étape suivante' }).click()
    await expect(page).toHaveURL(
      /\/offre\/individuelle\/v2\/\d+\/creation\/publication$/
    )
    await expect(
      page.getByText('Quand votre offre doit-elle être publiée ?')
    ).toBeVisible()

    await page.getByRole('button', { name: 'Publier' }).click()
    await page
      .getByRole('dialog', {
        name: 'Félicitations, vous avez créé votre offre !',
      })
      .getByRole('button', { name: 'Plus tard' })
      .click()

    await expect(page).toHaveURL(
      /\/offre\/individuelle\/v2\/\d+\/creation\/confirmation$/
    )
    await expect(
      page.getByRole('heading', {
        name: 'Votre offre a été publiée avec succès',
        exact: true,
      })
    ).toBeVisible()
  })

  test('I should be able to edit the description from the summary', async ({
    authenticatedPage: page,
  }) => {
    await page.getByRole('radio', { name: 'Bien', exact: true }).click()
    await page
      .getByRole('radio', { name: 'Instrument et matériel de musique' })
      .click()
    await page.getByRole('button', { name: 'Étape suivante' }).click()

    await page.getByLabel(/Titre du bien/).fill(OFFER_TITLE)
    await Promise.all([
      page.waitForResponse(isPostOfferResponse),
      clickSaveAndContinue(page),
    ])
    await page
      .getByLabel(/Prix \(en €\)/)
      .first()
      .fill('12')
    await clickSaveAndContinue(page)
    await expectSummaryPage(page)

    await page
      .getByRole('link', { name: 'Modifier la description de l’offre' })
      .click()
    await expect(page).toHaveURL(
      /\/offre\/individuelle\/v2\/\d+\/creation\/description$/
    )
    const titleInput = page.getByLabel(/Titre du bien/)
    await expect(titleInput).toHaveValue(OFFER_TITLE)
    await titleInput.fill(`${OFFER_TITLE} modifiée`)

    await Promise.all([
      page.waitForResponse(isPatchOffersResponse),
      clickSaveAndContinue(page),
    ])
    await clickSaveAndContinue(page)

    await expectSummaryPage(page)
    await expect(
      page.getByText(`${OFFER_TITLE} modifiée`).first()
    ).toBeVisible()
    const preview = page
      .getByRole('heading', { name: 'Aperçu indicatif dans l’app' })
      .locator('..')
    await expect(
      preview.getByText(`${OFFER_TITLE} modifiée`, { exact: true })
    ).toBeVisible()
  })
})
