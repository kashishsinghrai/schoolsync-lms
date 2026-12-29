// Playwright E2E tests for School Admin attendance dashboard, daily report, marking, overrides, and locks.

import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { expect, test, type Page, type TestInfo } from '@playwright/test'

interface AttendanceSeedCredentials {
  school_code: string
  school_name: string
  school_admin_email: string
  school_admin_password: string
  att_today: string
  att_past_date: string
  att_student_one_name: string
  att_student_one_card: string
  att_student_two_name: string
  att_student_two_card: string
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

async function assertPlainLanguage(page: Page): Promise<void> {
  const visibleText = await page.locator('body').innerText()
  for (const forbidden of [
    'SCHOOL_ADMIN',
    'NOT_MARKED',
    'CONSENT_PENDING',
    'LATE_REASON_REQUIRED',
    'ATTENDANCE_VERSION_CONFLICT',
    '/api/v1/',
    'Term 2 Fee Collection',
    'Teachers Present',
    'Parent Concern',
  ]) {
    expect(visibleText).not.toContain(forbidden)
  }
}

let seedData: AttendanceSeedCredentials
let seedFilePath: string

test.beforeAll(() => {
  seedFilePath = path.join(
    os.tmpdir(),
    `schoolsync-e2e-att-${process.pid}-${Date.now()}.json`,
  )
  execFileSync(
    resolveApiPythonExecutable(),
    [
      path.join(API_DIR, 'scripts', 'e2e_auth_seed.py'),
      '--include-attendance-fixtures',
      '--output-file',
      seedFilePath,
    ],
    {
      cwd: API_DIR,
      stdio: 'pipe',
    },
  )
  seedData = JSON.parse(fs.readFileSync(seedFilePath, 'utf-8')) as AttendanceSeedCredentials
})

test.afterAll(() => {
  if (seedFilePath && fs.existsSync(seedFilePath)) {
    fs.rmSync(seedFilePath, { force: true })
  }
})

test('School Admin manages daily attendance pulse, section marking, card scans, mandatory-reason overrides, and locks', async ({
  browser,
}, testInfo) => {
  const context = await browser.newContext({ viewport: { width: 1280, height: 840 } })
  const page = await context.newPage()

  await page.goto('/login')
  await page.getByLabel(/School Code/i).fill(seedData.school_code)
  await page.getByLabel(/Admin Email/i).fill(seedData.school_admin_email)
  await page.getByLabel(/^Password/i).fill(seedData.school_admin_password)
  await page.getByRole('button', { name: /Sign In to Portal/i }).click()

  // 1. Verify Home Dashboard shows real Attendance Pulse KPIs keeping Not Marked separate from Absent.
  const pulse = page.getByLabel("Today's attendance pulse")
  await expect(pulse).toBeVisible()
  await expect(pulse.getByText('Enrolled Today')).toBeVisible()
  await expect(pulse.getByText('Absent Today')).toBeVisible()
  await expect(pulse.getByText('Not Marked Today')).toBeVisible()
  await expect(page.getByText('Sections Needing Attention')).toBeVisible()
  await expect(page.getByText('Class 8 — Section A')).toBeVisible()
  await assertPlainLanguage(page)
  await saveScreenshot(page, testInfo, 'attendance-home-dashboard.png')

  // 2. Navigate directly to Section A attendance via the Attention list link.
  await page.getByRole('link', { name: 'Open Attendance' }).first().click()
  await expect(page).toHaveURL(/\/attendance\?/)

  const dailyMetrics = page.getByLabel('Daily attendance summary metrics')
  await expect(dailyMetrics.getByText('Not Marked')).toBeVisible()
  await expect(dailyMetrics.getByText(/1 section needing marks/i)).toBeVisible()

  // Both Section A students appear initially as Not marked (never Absent).
  const rosterTable = page.getByRole('table', { name: 'Section attendance roster' })
  await expect(rosterTable.getByText(seedData.att_student_one_name)).toBeVisible()
  await expect(rosterTable.getByText(seedData.att_student_two_name)).toBeVisible()
  await expect(rosterTable.locator('.vs-badge', { hasText: 'Not marked' })).toHaveCount(2)
  await saveScreenshot(page, testInfo, 'attendance-daily-report.png')

  // 3. Card scan on Student Two (missing ATTENDANCE_CARD consent) is blocked with clear guidance;
  // card scan on Student One (with consent) records PRESENT.
  await page.getByLabel(/Student Card Code/i).fill(seedData.att_student_two_card)
  await page.getByRole('button', { name: 'Scan Card' }).click()
  await expect(
    page.getByText(/You can still record manual attendance on the roster/i),
  ).toBeVisible()

  await page.getByLabel(/Student Card Code/i).fill(seedData.att_student_one_card)
  await page.getByRole('button', { name: 'Scan Card' }).click()
  await expect(
    page.getByText(new RegExp(`Recorded present via card scan for ${seedData.att_student_one_card}`, 'i')),
  ).toBeVisible()

  // 4. Mark remaining unmarked Student Two manually as Absent and submit Section A.
  await page.getByLabel(`Mark status for ${seedData.att_student_two_name}`).selectOption('ABSENT')
  await page.getByRole('button', { name: /Save & Submit Section/i }).click()
  await expect(page.getByText('Submitted attendance for Class 8 — Section A.')).toBeVisible()

  // 5. Correct Student Two from Absent to Excused with mandatory reason.
  const studentTwoRow = page.locator('tr', { hasText: seedData.att_student_two_name })
  await studentTwoRow.getByRole('button', { name: 'Correct / Override' }).click()
  const correctModal = page.getByRole('dialog', {
    name: `Correct Attendance: ${seedData.att_student_two_name}`,
  })
  await correctModal.getByLabel(/Updated Status/i).selectOption('EXCUSED')
  await correctModal.getByRole('button', { name: 'Save Correction' }).click()
  await expect(
    correctModal.getByText('Enter a correction reason of at least 3 characters.'),
  ).toBeVisible()
  await correctModal
    .getByLabel(/Correction Reason/i)
    .fill('Doctor note verified at school office')
  await correctModal.getByRole('button', { name: 'Save Correction' }).click()
  await expect(
    page.getByText(`Updated attendance mark for ${seedData.att_student_two_name} to excused.`),
  ).toBeVisible()

  // 6. Lock Section A with confirmation dialog, then unlock it cleanly.
  await page.getByRole('button', { name: 'Lock Session' }).click()
  const lockModal = page.getByRole('dialog', { name: 'Lock attendance session?' })
  await lockModal.getByRole('button', { name: 'Confirm Lock Session' }).click()
  await expect(page.getByText('Locked attendance session for Class 8 — Section A.')).toBeVisible()
  await saveScreenshot(page, testInfo, 'attendance-section-locked.png')

  await page.getByRole('button', { name: 'Unlock Session' }).click()
  const unlockModal = page.getByRole('dialog', { name: 'Unlock attendance session?' })
  await unlockModal.getByRole('button', { name: 'Confirm Unlock Session' }).click()
  await expect(page.getByText('Unlocked attendance session for Class 8 — Section A.')).toBeVisible()

  // 7. Switch to closed past date (3 days ago): verify mandatory reason past teacher cutoff.
  await page.getByLabel('Attendance Date').fill(seedData.att_past_date)
  await expect(
    page.getByText('Past teacher edit window — administrative reason required'),
  ).toBeVisible()

  await page.getByLabel(`Mark status for ${seedData.att_student_two_name}`).selectOption('PRESENT')
  await page.getByRole('button', { name: /Save & Submit Section/i }).click()
  await expect(
    page.getByText(/at least 3 characters before saving past cutoff/i),
  ).toBeVisible()

  await page
    .getByLabel(/Administrative Reason for Roster Entry/i)
    .fill('Approved signed paper register from teacher')
  await page.getByRole('button', { name: /Save & Submit Section/i }).click()
  await expect(page.getByText('Submitted attendance for Class 8 — Section A.')).toBeVisible()
  await saveScreenshot(page, testInfo, 'attendance-past-cutoff-saved.png')

  // 8. Check Audit History displays plain-language attendance events cleanly.
  const sidebar = page.getByLabel('Primary administration navigation')
  await sidebar.getByRole('link', { name: 'Audit History', exact: true }).click()
  await expect(page).toHaveURL(/\/audit-logs/)
  const auditTable = page.locator('table')
  await expect(auditTable.getByText('Attendance unlocked').first()).toBeVisible()
  await expect(auditTable.getByText('Attendance locked').first()).toBeVisible()
  await expect(auditTable.getByText('Attendance corrected').first()).toBeVisible()
  await assertPlainLanguage(page)
  await saveScreenshot(page, testInfo, 'attendance-audit-history.png')

  await context.close()
})
