// End-to-end browser security and workflow tests against real FastAPI and PostgreSQL.

import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { expect, test } from '@playwright/test'

interface SeedCredentials {
  school_code: string
  school_name: string
  school_admin_email: string
  school_admin_password: string
  reset_admin_email: string
  reset_admin_new_password: string
  super_admin_email: string
  super_admin_password: string
  verify_token: string
  reset_token: string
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

let seedData: SeedCredentials
let seedFilePath: string

test.beforeAll(() => {
  seedFilePath = path.join(
    os.tmpdir(),
    `schoolsync-e2e-seed-${process.pid}-${Date.now()}.json`,
  )
  execFileSync(
    resolveApiPythonExecutable(),
    [path.join(API_DIR, 'scripts', 'e2e_auth_seed.py'), '--output-file', seedFilePath],
    {
      cwd: API_DIR,
      stdio: 'pipe',
    },
  )
  seedData = JSON.parse(fs.readFileSync(seedFilePath, 'utf-8')) as SeedCredentials
})

test.afterAll(() => {
  if (seedFilePath && fs.existsSync(seedFilePath)) {
    fs.rmSync(seedFilePath, { force: true })
  }
})

test('School Admin login, CSRF-protected cookie restore on reload, role guard, and logout', async ({
  browser,
}) => {
  const context = await browser.newContext()
  const page = await context.newPage()

  const refreshRequests: string[] = []
  page.on('request', (req) => {
    if (req.url().endsWith('/api/v1/auth/refresh')) {
      refreshRequests.push(req.headers()['x-csrf-token'] ?? '')
    }
  })

  await page.goto('/')
  await expect(page).toHaveURL(/\/login\?next=%2F/)
  await expect(page.getByText('Choose admin portal to sign in')).toBeVisible()
  await expect(
    page.getByText('Teachers, parents, and students sign in through the SchoolSync mobile app.'),
  ).toBeVisible()
  expect(refreshRequests).toHaveLength(0)

  await page.getByLabel(/School Code/i).fill(seedData.school_code)
  await page.getByLabel(/Admin Email/i).fill(seedData.school_admin_email)
  await page.getByLabel(/^Password/i).fill(seedData.school_admin_password)

  const loginResponsePromise = page.waitForResponse(
    (res) => res.url().endsWith('/api/v1/auth/login') && res.request().method() === 'POST',
  )
  await page.getByRole('button', { name: /Sign In to Portal/i }).click()
  const loginRes = await loginResponsePromise
  expect(loginRes.status()).toBe(200)
  const loginBody = (await loginRes.json()) as Record<string, unknown>
  expect('refresh_token' in loginBody).toBe(false)

  await expect(page.getByText('Your Account')).toBeVisible()
  await expect(page.getByText('3 teachers in directory')).toBeVisible()
  await expect(page.getByText('3 students in directory')).toBeVisible()
  await expect(page.getByText('1 parent in directory')).toBeVisible()
  await expect(page.getByText(seedData.school_code).first()).toBeVisible()
  const schoolDetailsCard = page.locator('section', { hasText: 'School Details' })
  await expect(schoolDetailsCard.getByText('Status')).toHaveCount(0)
  if (process.env.E2E_SCREENSHOT_DIR) {
    fs.mkdirSync(process.env.E2E_SCREENSHOT_DIR, { recursive: true })
    await page.screenshot({
      path: path.join(process.env.E2E_SCREENSHOT_DIR, 'school-admin-home.png'),
      fullPage: true,
    })
  }

  const storageCounts = await page.evaluate(() => ({
    local: window.localStorage.length,
    session: window.sessionStorage.length,
  }))
  expect(storageCounts).toEqual({ local: 0, session: 0 })

  const cookiesAfterLogin = await context.cookies()
  expect(cookiesAfterLogin.some((c) => c.name === 'schoolsync_refresh' && c.httpOnly)).toBe(true)
  expect(cookiesAfterLogin.some((c) => c.name === 'schoolsync_csrf' && !c.httpOnly)).toBe(true)

  // Verify SCHOOL_ADMIN cannot view Platform Admin workspace.
  await page.goto('/platform')
  await expect(page.getByText('Insufficient Role Permissions')).toBeVisible()
  await expect(page.getByText('Oldest Pending Approvals')).toHaveCount(0)
  await page.getByRole('link', { name: 'Go to Your Workspace' }).click()
  await expect(page.getByText('Your Account')).toBeVisible()

  // Verify reload restores session via POST /api/v1/auth/refresh with X-CSRF-Token and /auth/me.
  const restoreRefreshPromise = page.waitForResponse(
    (res) => res.url().endsWith('/api/v1/auth/refresh') && res.request().method() === 'POST',
  )
  const restoreMePromise = page.waitForResponse(
    (res) => res.url().endsWith('/api/v1/auth/me') && res.request().method() === 'GET',
  )
  await page.reload()
  const refreshRes = await restoreRefreshPromise
  expect(refreshRes.status()).toBe(200)
  expect(refreshRes.request().headers()['x-csrf-token']).toBeTruthy()
  expect((await restoreMePromise).status()).toBe(200)
  await expect(page.getByText('Your Account')).toBeVisible()

  // Verify CSRF guard rejects cookie refresh without X-CSRF-Token.
  const missingCsrfStatus = await page.evaluate(async () => {
    const res = await fetch('/api/v1/auth/refresh', {
      method: 'POST',
      credentials: 'include',
    })
    const json = (await res.json()) as { error?: { code?: string } }
    return { status: res.status, code: json.error?.code }
  })
  expect(missingCsrfStatus).toEqual({ status: 403, code: 'CSRF_VALIDATION_FAILED' })

  // Verify logout via Account Menu revokes session cleanly with X-CSRF-Token.
  const logoutPromise = page.waitForResponse(
    (res) => res.url().endsWith('/api/v1/auth/logout') && res.request().method() === 'POST',
  )
  await page.getByRole('button', { name: /E2E School Principal/i }).click()
  await page.getByRole('menuitem', { name: 'Sign Out', exact: true }).click()
  const logoutRes = await logoutPromise
  expect(logoutRes.status()).toBe(200)
  expect(logoutRes.request().headers()['x-csrf-token']).toBeTruthy()

  await expect(page).toHaveURL(/\/login/)
  await page.reload()
  await expect(page.getByText('Choose admin portal to sign in')).toBeVisible()
  await context.close()
})

test('Platform Admin login, reload restore, and Sign Out All Devices', async ({ browser }) => {
  const context = await browser.newContext()
  const page = await context.newPage()

  await page.goto('/platform')
  await expect(page).toHaveURL(/\/platform\/login\?next=%2Fplatform/)
  await expect(page.getByRole('heading', { name: 'Platform Admin Sign In' })).toBeVisible()

  await page.getByLabel(/Platform Admin Email/i).fill(seedData.super_admin_email)
  await page.getByLabel(/^Password/i).fill(seedData.super_admin_password)

  const loginResPromise = page.waitForResponse(
    (res) =>
      res.url().endsWith('/api/v1/platform/auth/login') && res.request().method() === 'POST',
  )
  await page.getByRole('button', { name: /Sign In to Portal/i }).click()
  expect((await loginResPromise).status()).toBe(200)

  await expect(page.getByText('Oldest Pending Approvals')).toBeVisible()

  await page.reload()
  await expect(page.getByText('Oldest Pending Approvals')).toBeVisible()

  const logoutAllPromise = page.waitForResponse(
    (res) => res.url().endsWith('/api/v1/auth/logout-all') && res.request().method() === 'POST',
  )
  await page.getByRole('button', { name: /E2E Platform Operator/i }).click()
  await page.getByRole('menuitem', { name: 'Sign Out All Devices' }).click()
  await expect(page.getByRole('dialog', { name: 'Sign out on all devices?' })).toBeVisible()
  await page.getByRole('button', { name: 'Confirm Sign Out All Devices' }).click()
  expect((await logoutAllPromise).status()).toBe(200)

  await expect(page).toHaveURL(/\/platform\/login/)
  await expect(page.getByText('Signed out from all active devices.')).toBeVisible()
  await context.close()
})

test('Email verification and password reset pages complete end-to-end against API', async ({
  browser,
}) => {
  const context = await browser.newContext()
  const page = await context.newPage()

  await page.goto(`/verify-email?token=${encodeURIComponent(seedData.verify_token)}`)
  await expect(page.getByLabel(/Verification Token/i)).toHaveValue(seedData.verify_token)
  await page.getByRole('button', { name: /Verify School Email/i }).click()
  await expect(page.getByText('Email Verified')).toBeVisible()
  await expect(page.getByText(/currently pending review/i)).toBeVisible()

  await page.goto('/forgot-password')
  await page.getByLabel(/School Code/i).fill(seedData.school_code)
  await page.getByLabel(/Email Address/i).fill(seedData.school_admin_email)
  await page.getByRole('button', { name: /Send Reset Link/i }).click()
  await expect(page.getByText('Reset Request Accepted')).toBeVisible()

  await page.goto(`/reset-password?token=${encodeURIComponent(seedData.reset_token)}`)
  await page.getByLabel(/^New Password/i).fill(seedData.reset_admin_new_password)
  await page.getByLabel(/^Confirm New Password/i).fill(seedData.reset_admin_new_password)
  await page.getByRole('button', { name: /Update Password/i }).click()
  await expect(page.getByText('Password Updated')).toBeVisible()

  await page.getByRole('link', { name: /Sign In with New Password/i }).click()
  await page.getByLabel(/School Code/i).fill(seedData.school_code)
  await page.getByLabel(/Admin Email/i).fill(seedData.reset_admin_email)
  await page.getByLabel(/^Password/i).fill(seedData.reset_admin_new_password)
  await page.getByRole('button', { name: /Sign In to Portal/i }).click()

  await expect(page.getByText('Your Account')).toBeVisible()
  await expect(page.getByText(seedData.reset_admin_email)).toBeVisible()
  await context.close()
})
