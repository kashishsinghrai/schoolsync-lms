// Playwright E2E tests for School Admin timezone, academic years, classes, sections, and rosters.

import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { expect, test, type Page, type TestInfo } from '@playwright/test'

interface AcademicSeedCredentials {
  school_code: string
  school_name: string
  school_admin_email: string
  school_admin_password: string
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
    'CLASS_TEACHER',
    'CO_TEACHER',
    'ENROLMENT_ATTENDANCE_CONFLICT',
    'ROLL_NUMBER_TAKEN',
    'earliest_allowed_date',
    '/api/v1/',
    'Periods / Week',
    'Export Timetable',
    'Fees Management',
    'Active default',
    'Enroll students',
  ]) {
    expect(visibleText).not.toContain(forbidden)
  }
  await expect(page.getByRole('link', { name: /Transport/i })).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Fees & Receipts' })).toHaveAttribute('href', '/fees')
}

let seedData: AcademicSeedCredentials
let seedFilePath: string

test.beforeAll(() => {
  seedFilePath = path.join(
    os.tmpdir(),
    `schoolsync-e2e-academic-${process.pid}-${Date.now()}.json`,
  )
  execFileSync(
    resolveApiPythonExecutable(),
    [path.join(API_DIR, 'scripts', 'e2e_auth_seed.py'), '--output-file', seedFilePath],
    {
      cwd: API_DIR,
      stdio: 'pipe',
    },
  )
  seedData = JSON.parse(fs.readFileSync(seedFilePath, 'utf-8')) as AcademicSeedCredentials
})

test.afterAll(() => {
  if (seedFilePath && fs.existsSync(seedFilePath)) {
    fs.rmSync(seedFilePath, { force: true })
  }
})

test('School Admin configures timezone/years, classes/sections, teacher assignment, enrolments, transfer, and withdrawal', async ({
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

  // 1. Navigate to Academic Years & Timezone via sidebar.
  const sidebar = page.getByLabel('Primary administration navigation')
  await sidebar.getByRole('link', { name: 'Academic Years', exact: true }).click()
  await expect(page).toHaveURL(/\/academic-years/)
  await expect(page.getByText('2024-2025')).toBeVisible()

  // Update school timezone cleanly.
  await page.getByLabel('Timezone Region').selectOption('UTC')
  await page.getByRole('button', { name: 'Save Timezone' }).click()
  await expect(page.getByText('School timezone saved as UTC.')).toBeVisible()
  await page.getByLabel('Timezone Region').selectOption('Asia/Kolkata')
  await page.getByRole('button', { name: 'Save Timezone' }).click()
  await expect(page.getByText('School timezone saved as Asia/Kolkata.')).toBeVisible()

  // Create 2026-2027 academic year marked current, plus 2025-2026, and switch back with confirmation.
  await page.getByRole('button', { name: 'Add Academic Year' }).click()
  const addYearDialog = page.getByRole('dialog', { name: 'Add Academic Year' })
  await addYearDialog.getByLabel(/Academic Year Name/i).fill('2026-2027')
  await addYearDialog.getByLabel(/Start Date/i).fill('2026-04-01')
  await addYearDialog.getByLabel(/End Date/i).fill('2027-03-31')
  await expect(addYearDialog.getByText('Chosen date: 1 Apr 2026')).toBeVisible()
  await expect(addYearDialog.getByText('Chosen date: 31 Mar 2027')).toBeVisible()
  await addYearDialog.getByLabel(/Mark this academic year as current/i).check()
  await addYearDialog.getByRole('button', { name: 'Create Academic Year' }).click()
  await expect(page.getByText('Academic year 2026-2027 created.')).toBeVisible()

  const row2024 = page.locator('tr', { hasText: '2024-2025' })
  await row2024.getByRole('button', { name: 'Set as Current' }).click()
  const switchDialog = page.getByRole('dialog', { name: 'Set 2024-2025 as current?' })
  await switchDialog.getByRole('button', { name: 'Confirm Current Year' }).click()
  await expect(
    page.getByText('2024-2025 is now set as your current academic year.'),
  ).toBeVisible()

  const row2026 = page.locator('tr', { hasText: '2026-2027' })
  await row2026.getByRole('button', { name: 'Set as Current' }).click()
  await page
    .getByRole('dialog', { name: 'Set 2026-2027 as current?' })
    .getByRole('button', { name: 'Confirm Current Year' })
    .click()
  await expect(
    page.getByText('2026-2027 is now set as your current academic year.'),
  ).toBeVisible()
  await expect(row2026.getByText('In use')).toBeVisible()

  await assertPlainLanguageAndNoUnbuiltModules(page)
  await saveScreenshot(page, testInfo, 'academic-years.png')

  // Track section API requests to ensure section cards load from one batched call rather than per-card fetches.
  const perCardSectionRequests: string[] = []
  page.on('request', (request) => {
    if (request.method() === 'GET') {
      const pathname = new URL(request.url()).pathname
      if (/^\/api\/v1\/school\/sections\/[^/]+$/.test(pathname)) {
        perCardSectionRequests.push(pathname)
      }
    }
  })

  // 2. Navigate to Classes & Sections via sidebar.
  await sidebar.getByRole('link', { name: 'Classes & Sections', exact: true }).click()
  await expect(page).toHaveURL(/\/classes/)
  await expect(page.getByRole('combobox', { name: 'Academic Year' })).toBeVisible()

  // Create Class 8 and two sections (Section A, Section B) under 2026-2027.
  await page.getByRole('button', { name: 'Add Class', exact: true }).first().click()
  const addClassDialog = page.getByRole('dialog', { name: 'Add Class' })
  await addClassDialog.getByLabel(/Class Name/i).fill('Class 8')
  await addClassDialog.getByLabel(/Grade Level/i).selectOption('8')
  await addClassDialog.getByRole('button', { name: 'Create Class' }).click()
  await expect(page.getByText('Class Class 8 (Grade 8) created.')).toBeVisible()

  await page.getByRole('tab', { name: 'Class 8' }).click()

  await page.getByRole('button', { name: 'Add Class Section', exact: true }).first().click()
  const addSectionADialog = page.getByRole('dialog', { name: 'Add Class Section' })
  await addSectionADialog.getByLabel(/Section Name/i).fill('A')
  await addSectionADialog.getByLabel(/Room Label/i).fill('Room 204')
  await addSectionADialog.getByLabel(/Seat Capacity/i).fill('40')
  await addSectionADialog.getByRole('button', { name: 'Create Section' }).click()
  await expect(page.getByText('Section A added under Class 8.')).toBeVisible()

  await page.getByRole('button', { name: 'Add Class Section', exact: true }).first().click()
  const addSectionBDialog = page.getByRole('dialog', { name: 'Add Class Section' })
  await addSectionBDialog.getByLabel(/Section Name/i).fill('B')
  await addSectionBDialog.getByLabel(/Room Label/i).fill('Room 205')
  await addSectionBDialog.getByLabel(/Seat Capacity/i).fill('40')
  await addSectionBDialog.getByRole('button', { name: 'Create Section' }).click()
  await expect(page.getByText('Section B added under Class 8.')).toBeVisible()

  // Select Section A card explicitly and confirm "Selected" is a badge, not a button.
  const sectionACard = page.locator('article', { hasText: 'Class 8 — Section A' })
  const sectionBCard = page.locator('article', { hasText: 'Class 8 — Section B' })
  await sectionACard.getByRole('button', { name: 'Manage Roster' }).click()
  await expect(sectionACard.getByText('Selected')).toBeVisible()
  await expect(sectionACard.getByRole('button', { name: 'Selected' })).toHaveCount(0)
  await expect(sectionACard.getByText(/Class Teacher:\s*Not assigned/i)).toBeVisible()
  await expect(sectionACard.getByText(/0 students/)).toBeVisible()

  // 3. Assign teacher from searchable list (verify invited teacher is disabled and no ID input exists).
  await page.getByRole('button', { name: 'Assign Teacher', exact: true }).first().click()
  const assignDialog = page.getByRole('dialog', { name: 'Assign Teacher to Class 8 — A' })
  await expect(assignDialog.getByLabel(/Teacher ID/i)).toHaveCount(0)
  const invitedOption = assignDialog.getByRole('option', {
    name: /Invited Pending Teacher E2E/i,
  })
  await expect(invitedOption).toBeDisabled()

  await assignDialog.getByPlaceholder(/Search active teachers/i).fill('E2E Demo Teacher')
  await assignDialog.getByRole('button', { name: 'Search' }).click()
  await assignDialog.getByRole('option', { name: /E2E Demo Teacher/i }).click()
  await assignDialog.getByRole('button', { name: 'Assign Teacher' }).click()
  await expect(
    page.getByText('E2E Demo Teacher assigned to Class 8 — Section A.'),
  ).toBeVisible()
  await expect(sectionACard.getByText(/Class Teacher:\s*E2E Demo Teacher/i)).toBeVisible()

  // 4. Enrol two students from searchable student picker.
  await page.getByRole('button', { name: 'Enrol Student', exact: true }).first().click()
  const enrolDialog1 = page.getByRole('dialog', { name: 'Enrol Student in Class 8 — A' })
  await expect(enrolDialog1.getByLabel(/Student ID/i)).toHaveCount(0)
  await enrolDialog1.getByPlaceholder(/Search active students/i).fill('Student One')
  await enrolDialog1.getByRole('button', { name: 'Search' }).click()
  await enrolDialog1.getByRole('option', { name: /E2E Demo Student One/i }).click()
  await enrolDialog1.getByLabel(/Start Date/i).fill('2026-04-10')
  await expect(enrolDialog1.getByText('Chosen date: 10 Apr 2026')).toBeVisible()
  await enrolDialog1.getByLabel(/Roll Number/i).fill('1')
  await enrolDialog1.getByRole('button', { name: 'Enrol Student' }).click()
  await expect(
    page.getByText('E2E Demo Student One enrolled in Class 8 — Section A.'),
  ).toBeVisible()

  await page.getByRole('button', { name: 'Enrol Student', exact: true }).first().click()
  const enrolDialog2 = page.getByRole('dialog', { name: 'Enrol Student in Class 8 — A' })
  await enrolDialog2.getByPlaceholder(/Search active students/i).fill('Student Two')
  await enrolDialog2.getByRole('button', { name: 'Search' }).click()
  await enrolDialog2.getByRole('option', { name: /E2E Demo Student Two/i }).click()
  await enrolDialog2.getByLabel(/Start Date/i).fill('2026-04-10')
  await enrolDialog2.getByLabel(/Roll Number/i).fill('2')
  await enrolDialog2.getByRole('button', { name: 'Enrol Student' }).click()
  await expect(
    page.getByText('E2E Demo Student Two enrolled in Class 8 — Section A.'),
  ).toBeVisible()
  await expect(sectionACard.getByText(/2 students/)).toBeVisible()
  await expect(sectionBCard.getByText(/Class Teacher:\s*Not assigned/i)).toBeVisible()
  await expect(sectionBCard.getByText(/0 students/)).toBeVisible()

  // Confirm tables have zero horizontal overflow on 1280px desktop and capture workspace screenshot.
  const scrollContainers = page.locator('.vs-table-scroll')
  await expect(scrollContainers).toHaveCount(2)
  for (let i = 0; i < 2; i += 1) {
    const overflows = await scrollContainers
      .nth(i)
      .evaluate((el) => el.scrollWidth > el.clientWidth)
    expect(overflows).toBe(false)
  }
  await assertPlainLanguageAndNoUnbuiltModules(page)
  await saveScreenshot(page, testInfo, 'classes-sections-workspace.png')

  // 5. Unassign teacher with explicit confirmation modal.
  const teacherRow = page.locator('tr', { hasText: 'E2E Demo Teacher' })
  await teacherRow.getByRole('button', { name: 'Unassign' }).click()
  const unassignDialog = page.getByRole('dialog', { name: 'Unassign E2E Demo Teacher?' })
  await expect(unassignDialog).toBeVisible()
  await unassignDialog.getByRole('button', { name: 'Confirm Unassignment' }).click()
  await expect(
    page.getByText('E2E Demo Teacher unassigned from Class 8 — Section A.'),
  ).toBeVisible()
  await expect(sectionACard.getByText(/Class Teacher:\s*Not assigned/i)).toBeVisible()

  // 6. Transfer Student Two to Section B with confirmation dialog.
  const stu2Row = page.locator('tr', { hasText: 'E2E Demo Student Two' })
  await stu2Row.getByRole('button', { name: 'Transfer' }).click()
  const transferDialog = page.getByRole('dialog', { name: 'Transfer E2E Demo Student Two' })
  await expect(transferDialog.getByText('Transfer date rule')).toBeVisible()
  await expect(
    transferDialog.getByText(/last day in the current section is the day before the effective date/i),
  ).toBeVisible()
  await transferDialog.getByLabel(/Effective Date/i).fill('2026-05-01')
  await expect(
    transferDialog.getByText(
      'Chosen date: 1 May 2026 — last day in current section: 30 Apr 2026; starts new section: 1 May 2026.',
    ),
  ).toBeVisible()
  await transferDialog.getByLabel(/New Roll Number/i).fill('1')
  await saveScreenshot(page, testInfo, 'transfer-confirm-modal.png', false)
  await transferDialog.getByRole('button', { name: 'Confirm Transfer' }).click()
  await expect(
    page.getByText('E2E Demo Student Two transferred to Class 8 — Section B effective 1 May 2026.'),
  ).toBeVisible()
  await expect(sectionACard.getByText(/1 student\b/)).toBeVisible()
  await expect(sectionBCard.getByText(/1 student\b/)).toBeVisible()

  // 7. Switch to 2024-2025 archive year and test real attendance-conflict error + valid withdrawal.
  const yearSelect = page.getByLabel('Academic Year')
  const archiveYearOption = await yearSelect.locator('option', { hasText: '2024-2025' }).getAttribute('value')
  expect(archiveYearOption).toBeTruthy()
  await yearSelect.selectOption(archiveYearOption as string)
  await page.getByRole('tab', { name: 'All Classes' }).click()

  const attStudentRow = page.locator('tr', { hasText: 'Aarav Attendance Guard E2E' })
  await expect(attStudentRow).toBeVisible()
  await attStudentRow.getByRole('button', { name: 'Withdraw' }).click()
  const withdrawDialog = page.getByRole('dialog', {
    name: 'Withdraw Aarav Attendance Guard E2E?',
  })
  await expect(withdrawDialog.getByText('Withdrawal date rule')).toBeVisible()
  await expect(
    withdrawDialog.getByText(/last day in this section is the day before the effective date/i),
  ).toBeVisible()
  await withdrawDialog.getByLabel(/Effective Date/i).fill('2025-01-15')
  await expect(
    withdrawDialog.getByText(
      'Chosen date: 15 Jan 2025 — last day in section: 14 Jan 2025; withdrawn from 15 Jan 2025.',
    ),
  ).toBeVisible()
  await saveScreenshot(page, testInfo, 'withdraw-confirm-modal.png', false)
  await withdrawDialog.getByRole('button', { name: 'Confirm Withdrawal' }).click()

  // Real backend 409 ENROLMENT_ATTENDANCE_CONFLICT renders plain-English date guidance.
  await expect(
    withdrawDialog.getByText(
      /Attendance was already recorded through 15 Jan 2025 in the current section\. Choose 16 Jan 2025 or later as the effective date\./i,
    ),
  ).toBeVisible()
  await assertPlainLanguageAndNoUnbuiltModules(page)

  await withdrawDialog.getByLabel(/Effective Date/i).fill('2025-01-16')
  await withdrawDialog.getByRole('button', { name: 'Confirm Withdrawal' }).click()
  await expect(
    page.getByText('Aarav Attendance Guard E2E withdrawn from this section.'),
  ).toBeVisible()
  expect(perCardSectionRequests).toEqual([])

  await context.close()
})
