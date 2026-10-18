import { expect } from '@playwright/test'

/** Use the visible chooser at each breakpoint; stable component IDs stay API-independent. */
export async function chooseBuilderComponent(page, componentId) {
  await expect(page.getByTestId('venture-builder-page')).toBeVisible({ timeout: 15_000 })
  const mobile = page.locator('#builder-component-mobile')
  if (await mobile.isVisible()) {
    await mobile.selectOption(componentId)
  } else {
    await page.locator('#builder-domain').selectOption('')
    const title = (await mobile.locator(`option[value="${componentId}"]`).textContent()).split(' — ')[0]
    await page.locator('.cp-builder-component-list button').filter({ has: page.getByText(title, { exact: true }) }).click()
  }
}

export async function openFoundationTab(page) {
  await page.getByRole('tab', { name: 'Connections & foundations', exact: true }).click()
  await expect(page.getByTestId('venture-foundations')).toBeVisible()
}
