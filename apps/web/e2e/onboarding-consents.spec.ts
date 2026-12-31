// Playwright E2E tests for School Admin people directory, one-time codes, parent consents, and audit logs.

import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { expect, test, type Page, type TestInfo } from '@playwright/test'

interface OnboardingSeedCredentials {
  school_code: string
  school_name: string
  school_admin_email: string
  school_admin_password: string
  pending_student_name: string
  pending_student_admission_number: string
  pending_parent_invite_email: string
  expired_teacher_invite_email: string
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
  if (fullPage) {
    await page.evaluate(() => window.scrollTo(0, 0))
  }
  const buffer = await page.screenshot({ fullPage })
  await testInfo.attach(fileName, { body: buffer, contentType: 'image/png' })
  const outDir = process.env.E2E_SCREENSHOT_DIR
  if (outDir) {
    fs.mkdirSync(outDir, { recursive: true })
    fs.writeFileSync(path.join(outDir, fileName), buffer)
  }
}

async function assertPlainLanguageAndNoUnbuiltModules(page: Page): Promise<void> {
  const visibleText = await page.locator('body').innerText()
  for (const forbidden of [
    'SCHOOL_ADMIN',
    'PARENT_REVOCATION_OVERRIDE_FORBIDDEN',
    'DATA_PROCESSING',
    'ATTENDANCE_CARD',
    'ADMIN_OFFLINE_FORM',
    '/api/v1/',
    'Bulk Import CSV',
    'Fees Management',
  ]) {
    expect(visibleText).not.toContain(forbidden)
  }
  await expect(page.getByRole('link', { name: /Transport/i })).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Fees & Receipts' })).toHaveAttribute('href', '/fees')
}

let seedData: OnboardingSeedCredentials
let seedFilePath: string

test.beforeAll(() => {
  seedFilePath = path.join(
    os.tmpdir(),
    `schoolsync-e2e-people-${process.pid}-${Date.now()}.json`,
  )
  execFileSync(
    resolveApiPythonExecutable(),
    [
      path.join(API_DIR, 'scripts', 'e2e_auth_seed.py'),
      '--include-onboarding-fixtures',
      '--output-file',
      seedFilePath,
    ],
    {
      cwd: API_DIR,
      stdio: 'pipe',
    },
  )
  seedData = JSON.parse(fs.readFileSync(seedFilePath, 'utf-8')) as OnboardingSeedCredentials
})

test.afterAll(() => {
  if (seedFilePath && fs.existsSync(seedFilePath)) {
    fs.rmSync(seedFilePath, { force: true })
  }
})

test('School Admin manages students, one-time codes, invites, parent links, non-override consents, and audit logs', async ({
  browser,
}, testInfo) => {
  const context = await browser.newContext({ viewport: { width: 1280, height: 840 } })
  const page = await context.newPage()

  await page.goto('/login')
  await page.getByLabel(/School Code/i).fill(seedData.school_code)
  await page.getByLabel(/Admin Email/i).fill(seedData.school_admin_email)
  await page.getByLabel(/^Password/i).fill(seedData.school_admin_password)
  await page.getByRole('button', { name: /Sign In to Portal/i }).click()
  await expect(page.getByText('Your Account')).toBeVisible()

  // 1. Navigate to Students & Teachers via sidebar matching Stitch layout.
  const sidebar = page.getByLabel('Primary administration navigation')
  await sidebar.getByRole('link', { name: 'Students & Teachers', exact: true }).click()
  await expect(page).toHaveURL(/\/people/)
  await expect(page.getByRole('tab', { name: /Students \(4\)/ })).toBeVisible()
  await expect(page.getByRole('tab', { name: /Parents \(1\)/ })).toBeVisible()
  await expect(page.getByRole('tab', { name: /Teachers \(3\)/ })).toBeVisible()
  await expect(page.getByRole('tab', { name: /Invitations \(3\)/ })).toBeVisible()
  // Verify personally revoked seeded student displays "Withdrawn", not "Pending".
  const seededRevokedStudentRow = page.locator('tr', { hasText: 'Aarav Attendance Guard E2E' })
  await expect(seededRevokedStudentRow.getByText('Withdrawn', { exact: true })).toBeVisible()
  // Verify directory search input has room for the full placeholder without clipping.
  const searchBox = await page.getByLabel('Search directory').boundingBox()
  expect(searchBox?.width ?? 0).toBeGreaterThanOrEqual(360)
  await assertPlainLanguageAndNoUnbuiltModules(page)
  await saveScreenshot(page, testInfo, 'people-students-tab.png')

  // 2. Provision a contact-less student -> view one-time code -> close deletes code; never in storage.
  await page.getByRole('button', { name: 'Add Student', exact: true }).click()
  const addDialog = page.getByRole('dialog', { name: 'Add Student Profile' })
  await addDialog.getByLabel(/Student Full Name/i).fill('Ananya Onboarding E2E')
  await addDialog.getByLabel(/Admission Number/i).fill('ADM-E2E-NEW-1')
  await addDialog.getByLabel(/Grade Level/i).selectOption('8')
  await addDialog.getByRole('button', { name: /Create Student & Generate Code/i }).click()

  const slipDialog = page.getByRole('dialog', {
    name: 'One-Time Activation Code for Ananya Onboarding E2E',
  })
  await expect(slipDialog).toBeVisible()
  const issuedCode = (await slipDialog.getByTestId('one-time-code-value').innerText()).trim()
  expect(issuedCode.length).toBeGreaterThanOrEqual(6)
  await saveScreenshot(page, testInfo, 'student-activation-slip.png', false)

  const storageCounts = await page.evaluate(() => ({
    local: window.localStorage.length,
    session: window.sessionStorage.length,
  }))
  expect(storageCounts).toEqual({ local: 0, session: 0 })

  // Escape and outside backdrop click must NOT close the one-time activation code dialog.
  await page.keyboard.press('Escape')
  await expect(slipDialog).toBeVisible()
  await page.locator('.vs-modal-backdrop').click({ position: { x: 8, y: 8 } })
  await expect(slipDialog).toBeVisible()

  await slipDialog.getByRole('button', { name: 'Done, Close Slip' }).click()
  await expect(page.getByText(issuedCode)).toHaveCount(0)
  await expect(page.getByText('Ananya Onboarding E2E', { exact: true })).toBeVisible()

  // 3. Reissue activation code for seeded unactivated student cleanly.
  const pendingRow = page.locator('tr', { hasText: seedData.pending_student_name })
  await pendingRow.getByRole('button', { name: 'Edit' }).click()
  const editPendingDialog = page.getByRole('dialog', {
    name: `Edit ${seedData.pending_student_name}`,
  })
  await editPendingDialog.getByRole('button', { name: 'Reissue Activation Code' }).click()
  await editPendingDialog.getByRole('button', { name: 'Confirm Reissue Code' }).click()
  const reissueDialog = page.getByRole('dialog', {
    name: `One-Time Activation Code for ${seedData.pending_student_name}`,
  })
  await expect(reissueDialog).toBeVisible()
  const reissuedCode = (await reissueDialog.getByTestId('one-time-code-value').innerText()).trim()
  expect(reissuedCode.length).toBeGreaterThanOrEqual(6)
  await reissueDialog.getByRole('button', { name: 'Done, Close Slip' }).click()
  await expect(page.getByText(reissuedCode)).toHaveCount(0)

  // 4. Link E2E Demo Parent to newly created student & record signed paper consents.
  const newStudentRow = page.locator('tr', { hasText: 'Ananya Onboarding E2E' })
  await newStudentRow.getByRole('button', { name: 'Parents & Consent' }).click()
  const newConsentModal = page.getByRole('dialog', {
    name: 'Parents & Consent: Ananya Onboarding E2E',
  })
  await newConsentModal.getByPlaceholder(/Search active parents/i).fill('E2E Demo Parent')
  await newConsentModal.getByRole('button', { name: 'Search' }).click()
  await newConsentModal.getByRole('option', { name: /E2E Demo Parent/i }).click()
  await newConsentModal.getByRole('button', { name: 'Link Parent' }).click()
  await expect(
    newConsentModal.getByText('E2E Demo Parent linked to Ananya Onboarding E2E.'),
  ).toBeVisible()

  await newConsentModal
    .getByLabel(/Paper Form Reference/i)
    .fill('Signed admission consent slip #E2E-101')
  await newConsentModal.getByRole('button', { name: 'Save Paper Consent Record' }).click()
  await expect(
    newConsentModal.getByText('Recorded offline data processing decision for E2E Demo Parent.'),
  ).toBeVisible()
  await newConsentModal.getByRole('button', { name: 'Close', exact: true }).click()

  // 5. Open personally mobile-revoked student -> verify UI blocks overriding parent decision!
  const revokedRow = page.locator('tr', { hasText: 'Aarav Attendance Guard E2E' })
  await revokedRow.getByRole('button', { name: 'Parents & Consent' }).click()
  const revokedModal = page.getByRole('dialog', {
    name: 'Parents & Consent: Aarav Attendance Guard E2E',
  })
  await expect(revokedModal.getByText('Consent withdrawn by a linked parent')).toBeVisible()
  await expect(revokedModal.getByText('Cannot override parent decision')).toBeVisible()
  await expect(revokedModal.getByLabel('Grant consent')).toBeDisabled()
  await expect(
    revokedModal.getByRole('button', { name: 'Save Paper Consent Record' }),
  ).toBeDisabled()
  await revokedModal.getByText('Cannot override parent decision').scrollIntoViewIfNeeded()
  await saveScreenshot(page, testInfo, 'student-parent-consent-revoked.png', false)
  await revokedModal.getByRole('button', { name: 'Close', exact: true }).click()

  // 6. Inspect Parents, Teachers, and Invitations tabs + edit profile + invite resend.
  await page.getByRole('tab', { name: /Parents/i }).click()
  await expect(page.getByText('E2E Demo Parent', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Edit Profile' }).first().click()
  const editParentModal = page.getByRole('dialog', { name: 'Edit Parent: E2E Demo Parent' })
  await editParentModal.getByLabel(/Mobile Number/i).fill('+919822012345')
  await editParentModal.getByRole('button', { name: 'Save Changes' }).click()
  await expect(page.getByText(/\+919822012345/)).toBeVisible()
  await saveScreenshot(page, testInfo, 'people-parents-tab.png')

  await page.getByRole('tab', { name: /Teachers/i }).click()
  await expect(page.getByText('E2E Demo Teacher', { exact: true })).toBeVisible()
  await saveScreenshot(page, testInfo, 'people-teachers-tab.png')

  await page.getByRole('tab', { name: /Invitations/i }).click()
  await expect(page.getByText(seedData.pending_parent_invite_email)).toBeVisible()
  await expect(page.getByText(seedData.expired_teacher_invite_email)).toBeVisible()
  const contactlessInviteRow = page
    .locator('tr', { hasText: seedData.pending_student_name })
    .first()
  await expect(contactlessInviteRow).toBeVisible()
  await expect(
    contactlessInviteRow.getByText(new RegExp(seedData.pending_student_admission_number)),
  ).toBeVisible()
  await expect(
    contactlessInviteRow.getByRole('button', { name: 'Reissue Code' }),
  ).toBeVisible()
  const inviteSearchBox = await page.getByLabel('Search directory').boundingBox()
  expect(inviteSearchBox?.width ?? 0).toBeGreaterThanOrEqual(360)
  await saveScreenshot(page, testInfo, 'people-invites-tab.png')

  const pendingInviteRow = page.locator('tr', {
    hasText: seedData.pending_parent_invite_email,
  })
  await pendingInviteRow.getByRole('button', { name: 'Resend' }).click()
  const resendModal = page.getByRole('dialog', { name: 'Resend Onboarding Invitation' })
  await resendModal.getByLabel(/Full Name/i).fill('Resent E2E Parent')
  await resendModal.getByRole('button', { name: 'Send Fresh Invitation' }).click()
  await expect(page.getByText(/Parent invitation created\./i)).toBeVisible()

  // 7. Navigate to School Audit History via sidebar and filter cleanly.
  await sidebar.getByRole('link', { name: 'Audit History', exact: true }).click()
  await expect(page).toHaveURL(/\/audit-logs/)
  const auditTable = page.locator('table')
  await expect(auditTable.getByText('Student added').first()).toBeVisible()
  await expect(auditTable.getByText('Consent decision recorded').first()).toBeVisible()

  await page.getByLabel('Event').selectOption('PARENT_CONSENT_RECORDED')
  await page.getByRole('button', { name: 'Apply Filters' }).click()
  await expect(auditTable.getByText('Consent decision recorded').first()).toBeVisible()
  await expect(auditTable.getByText('Ananya Onboarding E2E').first()).toBeVisible()
  await expect(auditTable.getByText('Aarav Attendance Guard E2E').first()).toBeVisible()
  await expect(auditTable.getByText('E2E Demo Parent').first()).toBeVisible()
  await assertPlainLanguageAndNoUnbuiltModules(page)
  await saveScreenshot(page, testInfo, 'school-audit-history.png')

  await context.close()
})
