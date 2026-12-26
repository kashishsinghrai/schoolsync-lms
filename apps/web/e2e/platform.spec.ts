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

  // Overview loads real school counts and pending approval queue.
  await expect(page.getByText('Pending Approval Queue')).toBeVisible()
  const summary = page.getByLabel('School registration summary')
  await expect(summary.getByText('Pending Approval')).toBeVisible()
  await expect(summary.getByText('Approved Schools')).toBeVisible()
  await expect(summary.getByText('Suspended Schools')).toBeVisible()
  await expect(page.getByText(seedData.review_school_name)).toBeVisible()
  await assertPlainLanguageScreen(page)
  await saveScreenshot(page, testInfo, 'platform-overview.png')

  // Approve pending school from Platform Home queue.
  const reviewRow = page.locator('tr', { hasText: seedData.review_school_name })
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

  // Navigate to Schools directory and inspect all statuses cleanly.
  await page.getByRole('link', { name: 'Schools', exact: true }).click()
  await expect(page).toHaveURL(/\/platform\/schools/)
  await expect(page.getByRole('heading', { name: 'Schools', level: 1 })).toBeVisible()
  await assertPlainLanguageScreen(page)
  await saveScreenshot(page, testInfo, 'platform-schools.png')

  // Reject pending candidate school via Schools directory.
  await page.getByRole('button', { name: 'Pending Review' }).click()
  const rejectRow = page.locator('tr', { hasText: seedData.reject_school_name })
  await expect(rejectRow).toBeVisible()
  await rejectRow.getByRole('button', { name: 'Reject' }).click()
  const rejectDialog = page.getByRole('dialog', {
    name: `Reject ${seedData.reject_school_name}`,
  })
  await rejectDialog.getByLabel(/Rejection Reason/i).fill('Incomplete trust document')
  await rejectDialog.getByRole('button', { name: 'Reject School' }).click()
  await expect(
    page.getByText(`${seedData.reject_school_name} has been rejected.`),
  ).toBeVisible()

  // Filter Approved schools and suspend active target school.
  await page.getByRole('button', { name: 'Approved', exact: true }).click()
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

  // Navigate to Audit History and filter by School approved events.
  await page.getByRole('link', { name: 'Audit History' }).click()
  await expect(page).toHaveURL(/\/platform\/audit-logs/)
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
