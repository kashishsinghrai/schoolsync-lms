// Playwright end-to-end tests for Platform Admin Overview, Schools review flows, and Audit History.

import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { expect, test, type Page, type TestInfo } from '@playwright/test'

interface PlatformSeedCredentials {
  super_admin_email: string
  super_admin_password: string
  review_school_code: string
  review_school_name: string
  unverified_school_code: string
  unverified_school_name: string
  reject_school_code: string
  reject_school_name: string
  suspend_school_code: string
  suspend_school_name: string
}

const E2E_DIR = path.dirname(fileURLToPath(import.meta.url))
const API_DIR = path.resolve(E2E_DIR, '../../api')

function resolveApiPythonExecutable(): string {
  const winVenv = path.join(API_DIR, '.venv', 'Scripts', 'python.exe')
  if (fs.existsSync(winVenv)) {
    return winVenv
  }
  const posixVenv = path.join(API_DIR, '.venv', 'bin', 'python')
  if (fs.existsSync(posixVenv)) {
    return posixVenv
  }
  return 'python'
}

async function saveScreenshot(
  page: Page,
  testInfo: TestInfo,
  fileName: string,
  fullPage = true,
): Promise<void> {
  const buffer = await page.screenshot({ fullPage })
  await testInfo.attach(fileName, { body: buffer, contentType: 'image/png' })
  const outDir = process.env.E2E_SCREENSHOT_DIR
  if (outDir) {
    fs.mkdirSync(outDir, { recursive: true })
    fs.writeFileSync(path.join(outDir, fileName), buffer)
  }
}

async function assertPlainLanguageScreen(page: Page): Promise<void> {
  const visibleText = await page.locator('body').innerText()
  for (const forbidden of [
    'PR 4',
    'SUPER_ADMIN',
    'SCHOOL_ADMIN',
    'PENDING_APPROVAL',
    '/api/v1/',
    'Verify Session',
    'SCHOOL_APPROVED',
    'SCHOOL_REJECTED',
    'SCHOOL_SUSPENDED',
    'SCHOOL_REACTIVATED',
  ]) {
    expect(visibleText).not.toContain(forbidden)
  }
}

let seedData: PlatformSeedCredentials
let seedFilePath: string

test.beforeAll(() => {
  seedFilePath = path.join(
    os.tmpdir(),
    `schoolsync-e2e-platform-${process.pid}-${Date.now()}.json`,
  )
  execFileSync(
    resolveApiPythonExecutable(),
    [path.join(API_DIR, 'scripts', 'e2e_auth_seed.py'), '--output-file', seedFilePath],
    {
      cwd: API_DIR,
      stdio: 'pipe',
    },
  )
  seedData = JSON.parse(fs.readFileSync(seedFilePath, 'utf-8')) as PlatformSeedCredentials
})

test.afterAll(() => {
  if (seedFilePath && fs.existsSync(seedFilePath)) {
    fs.rmSync(seedFilePath, { force: true })
  }
})

test('Platform Admin reviews schools, views real counts, suspends access, and audits activity', async ({
  browser,
}, testInfo) => {
  const context = await browser.newContext({ viewport: { width: 1280, height: 840 } })
  const page = await context.newPage()

  await page.goto('/platform/login')
  await page.getByLabel(/Platform Admin Email/i).fill(seedData.super_admin_email)
  await page.getByLabel(/^Password/i).fill(seedData.super_admin_password)
  await page.getByRole('button', { name: /Sign In to Portal/i }).click()

  // Overview loads real school counts and only the 5 oldest pending schools.
  await expect(page.getByText('Oldest Pending Approvals')).toBeVisible()
  const summary = page.getByLabel('School registration summary')
  await expect(summary.getByText('Pending Approval')).toBeVisible()
  await expect(summary.getByText('Approved Schools')).toBeVisible()
  await expect(summary.getByText('Suspended Schools')).toBeVisible()
  const overviewRows = page.locator('tbody tr')
  await expect(overviewRows.first()).toBeVisible()
  expect(await overviewRows.count()).toBeLessThanOrEqual(5)
  expect(await page.locator('tbody .vs-btn--danger').count()).toBe(0)
  await assertPlainLanguageScreen(page)
  await saveScreenshot(page, testInfo, 'platform-overview.png')

  // Navigate to Schools directory and inspect table styling + search controls cleanly.
  await page.getByRole('link', { name: 'Schools', exact: true }).click()
  await expect(page).toHaveURL(/\/platform\/schools/)
  await expect(page.getByRole('heading', { name: 'Schools', level: 1 })).toBeVisible()
  await expect(page.locator('tbody tr').first()).toBeVisible()
  expect(await page.locator('tbody .vs-btn--danger').count()).toBe(0)
  const hasHorizontalTableOverflow = await page
    .locator('.vs-table-scroll')
    .evaluate((el) => el.scrollWidth > el.clientWidth)
  expect(hasHorizontalTableOverflow).toBe(false)
  await assertPlainLanguageScreen(page)
  await saveScreenshot(page, testInfo, 'platform-schools.png')

  // Search unverified pending school by code -> shows Review button and requires verification note.
  const searchInput = page.getByLabel('Search schools by name or code')
  await searchInput.fill(seedData.unverified_school_code)
  await page.getByRole('button', { name: 'Search' }).click()
  const unverifiedRow = page.locator('tr', { hasText: seedData.unverified_school_name })
  await expect(unverifiedRow).toBeVisible()
  await expect(unverifiedRow.getByText('Verification note needed')).toBeVisible()
  await unverifiedRow.getByRole('button', { name: 'Review' }).click()
  const reviewDialog = page.getByRole('dialog', {
    name: `Review ${seedData.unverified_school_name}`,
  })
  await expect(reviewDialog.getByText('Verification note required')).toBeVisible()
  await reviewDialog
    .getByLabel(/Offline Verification Note/i)
    .fill(`Verified principal by telephone (${seedData.unverified_school_code}).`)
  await reviewDialog.getByRole('button', { name: 'Approve School' }).click()
  await expect(
    page.getByText(`${seedData.unverified_school_name} has been approved.`),
  ).toBeVisible()

  // Search verified pending school by code and approve it cleanly.
  await searchInput.fill(seedData.review_school_code)
  await page.getByRole('button', { name: 'Search' }).click()
  const reviewRow = page.locator('tr', { hasText: seedData.review_school_name })
  await expect(reviewRow).toBeVisible()
  await reviewRow.getByRole('button', { name: 'Approve' }).click()
  const approveDialog = page.getByRole('dialog', {
    name: `Approve ${seedData.review_school_name}`,
  })
  await expect(approveDialog).toBeVisible()
  await approveDialog
    .getByLabel(/Verification Note/i)
    .fill(`Confirmed school registration ${seedData.review_school_code}.`)
  await approveDialog.getByRole('button', { name: 'Approve School' }).click()
  await expect(
    page.getByText(`${seedData.review_school_name} has been approved.`),
  ).toBeVisible()

  // Filter Pending Review and search reject candidate school.
  await page.getByRole('button', { name: 'Pending Review' }).click()
  await searchInput.fill(seedData.reject_school_code)
  await page.getByRole('button', { name: 'Search' }).click()
  const rejectRow = page.locator('tr', { hasText: seedData.reject_school_name })
  await expect(rejectRow).toBeVisible()
  await rejectRow.getByRole('button', { name: 'Reject' }).click()
  const rejectDialog = page.getByRole('dialog', {
    name: `Reject ${seedData.reject_school_name}`,
  })
  await expect(rejectDialog.getByRole('button', { name: 'Reject School' })).toHaveClass(
    /vs-btn--danger/,
  )
  await rejectDialog.getByLabel(/Rejection Reason/i).fill('Incomplete trust document')
  await rejectDialog.getByRole('button', { name: 'Reject School' }).click()
  await expect(
    page.getByText(`${seedData.reject_school_name} has been rejected.`),
  ).toBeVisible()

  // Filter Approved schools, search suspend target, and suspend cleanly.
  await page.getByRole('button', { name: 'Approved', exact: true }).click()
  await searchInput.fill(seedData.suspend_school_code)
  await page.getByRole('button', { name: 'Search' }).click()
  const suspendRow = page.locator('tr', { hasText: seedData.suspend_school_name })
  await expect(suspendRow).toBeVisible()
  await suspendRow.getByRole('button', { name: 'Suspend' }).click()
  const suspendDialog = page.getByRole('dialog', {
    name: `Suspend ${seedData.suspend_school_name}`,
  })
  await expect(suspendDialog).toBeVisible()
  await saveScreenshot(page, testInfo, 'platform-suspend-modal.png', false)
  await suspendDialog.getByLabel(/Suspension Reason/i).fill('Temporary compliance hold')
  await suspendDialog.getByRole('button', { name: 'Suspend School' }).click()
  await expect(
    page.getByText(`${seedData.suspend_school_name} has been suspended.`),
  ).toBeVisible()

  // Filter Suspended schools, verify quiet outline Reactivate action, and reactivate cleanly.
  await page.getByRole('button', { name: 'Suspended', exact: true }).click()
  await searchInput.fill(seedData.suspend_school_code)
  await page.getByRole('button', { name: 'Search' }).click()
  const reactivateRow = page.locator('tr', { hasText: seedData.suspend_school_name })
  await expect(reactivateRow).toBeVisible()
  const rowReactivateBtn = reactivateRow.getByRole('button', { name: 'Reactivate' })
  await expect(rowReactivateBtn).toHaveClass(/vs-btn--outlinePrimary/)
  await expect(rowReactivateBtn).not.toHaveClass(/vs-btn--primary/)
  await rowReactivateBtn.click()
  const reactivateDialog = page.getByRole('dialog', {
    name: `Reactivate ${seedData.suspend_school_name}`,
  })
  await expect(reactivateDialog).toBeVisible()
  await expect(reactivateDialog.getByText(/must sign in fresh/i)).toBeVisible()
  await saveScreenshot(page, testInfo, 'platform-reactivate-modal.png', false)
  await reactivateDialog.getByLabel(/Reactivation Reason/i).fill('Compliance issue resolved')
  await reactivateDialog.getByRole('button', { name: 'Reactivate School' }).click()
  await expect(
    page.getByText(`${seedData.suspend_school_name} has been reactivated.`),
  ).toBeVisible()

  // Reactivated school returns to Approved list with Suspend available again.
  await page.getByRole('button', { name: 'Approved', exact: true }).click()
  const restoredRow = page.locator('tr', { hasText: seedData.suspend_school_name })
  await expect(restoredRow).toBeVisible()
  await expect(restoredRow.getByRole('button', { name: 'Suspend' })).toBeVisible()

  // Navigate to Audit History and verify both School approved and School reactivated entries.
  await page.getByRole('link', { name: 'Audit History' }).click()
  await expect(page).toHaveURL(/\/platform\/audit-logs/)
  await page.getByLabel('Event').selectOption('SCHOOL_REACTIVATED')
  await page.getByRole('button', { name: 'Apply Filters' }).click()
  await expect(page.getByText('Status: Suspended to Approved').first()).toBeVisible()
  await expect(page.getByText('Reason: Compliance issue resolved').first()).toBeVisible()
  await assertPlainLanguageScreen(page)

  await page.getByLabel('Event').selectOption('SCHOOL_APPROVED')
  await page.getByRole('button', { name: 'Apply Filters' }).click()
  await expect(page.getByText('Status: Pending review to Approved').first()).toBeVisible()
  await expect(
    page.getByText(`Verification note: Confirmed school registration ${seedData.review_school_code}.`),
  ).toBeVisible()
  await assertPlainLanguageScreen(page)
  await saveScreenshot(page, testInfo, 'platform-audit-history.png')

  // Capture user account menu & multi-device sign-out confirmation dialog.
  await page.getByRole('button', { name: /E2E Platform Operator/i }).click()
  await expect(page.getByRole('menu', { name: 'Account menu' })).toBeVisible()
  await saveScreenshot(page, testInfo, 'platform-account-menu.png', false)
  await page.getByRole('menuitem', { name: 'Sign Out All Devices' }).click()
  await expect(page.getByRole('dialog', { name: 'Sign out on all devices?' })).toBeVisible()
  await page.getByRole('button', { name: 'Confirm Sign Out All Devices' }).click()
  await expect(page).toHaveURL(/\/platform\/login/)

  await context.close()
})
