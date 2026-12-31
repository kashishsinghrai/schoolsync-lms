// Application route map connecting public auth pages, session guards, and lazy-loaded consoles.

import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './auth/AuthContext'
import { useAuth } from './auth/useAuth'
import { RedirectIfAuthenticated, RequireAuth, RequireRole } from './auth/RouteGuards'
import { AppShell } from './components/layout/AppShell'
import { Card, CardBody, ErrorBoundary, Skeleton } from './components/ui'

const LoginPage = lazy(() => import('./routes/LoginPage'))
const RegisterSchoolPage = lazy(() => import('./routes/RegisterSchoolPage'))
const VerifyEmailPage = lazy(() => import('./routes/VerifyEmailPage'))
const AcceptInvitePage = lazy(() => import('./routes/AcceptInvitePage'))
const ForgotPasswordPage = lazy(() => import('./routes/ForgotPasswordPage'))
const ResetPasswordPage = lazy(() => import('./routes/ResetPasswordPage'))
const SchoolAdminHomePage = lazy(() => import('./routes/SchoolAdminHomePage'))
const AttendanceDashboardPage = lazy(() => import('./routes/AttendanceDashboardPage'))
const AcademicYearsPage = lazy(() => import('./routes/AcademicYearsPage'))
const AcademicCalendarPage = lazy(() => import('./routes/AcademicCalendarPage'))
const HomeworkDoubtsPage = lazy(() => import('./routes/HomeworkDoubtsPage'))
const ExamsAssessmentsPage = lazy(() => import('./routes/ExamsAssessmentsPage'))
const ClassesSectionsPage = lazy(() => import('./routes/ClassesSectionsPage'))
const PeopleProfilesPage = lazy(() => import('./routes/PeopleProfilesPage'))
const FeesManagementPage = lazy(() => import('./routes/FeesManagementPage'))
const ConcernsTrustPage = lazy(() => import('./routes/ConcernsTrustPage'))
const SchoolAuditPage = lazy(() => import('./routes/SchoolAuditPage'))
const PlatformHomePage = lazy(() => import('./routes/PlatformHomePage'))
const PlatformSchoolsPage = lazy(() => import('./routes/PlatformSchoolsPage'))
const PlatformAuditPage = lazy(() => import('./routes/PlatformAuditPage'))

function RouteLoadingFallback() {
  return (
    <div className="vs-auth-loading">
      <Card>
        <CardBody>
          <Skeleton lines={4} label="Loading admin view" />
        </CardBody>
      </Card>
    </div>
  )
}

function SchoolWorkspaceEntry() {
  const { user } = useAuth()
  if (user?.role === 'SUPER_ADMIN') {
    return <Navigate to="/platform" replace />
  }
  return (
    <RequireRole allowedRoles={['SCHOOL_ADMIN']}>
      <AppShell pageTitle="School Workspace">
        <SchoolAdminHomePage />
      </AppShell>
    </RequireRole>
  )
}

export function AppRoutes() {
  return (
    <ErrorBoundary>
      <Suspense fallback={<RouteLoadingFallback />}>
        <Routes>
          <Route
            path="/login"
            element={
              <RedirectIfAuthenticated>
                <LoginPage key="school" defaultPortal="SCHOOL_ADMIN" />
              </RedirectIfAuthenticated>
            }
          />
          <Route
            path="/platform/login"
            element={
              <RedirectIfAuthenticated>
                <LoginPage key="platform" defaultPortal="SUPER_ADMIN" />
              </RedirectIfAuthenticated>
            }
          />
          <Route path="/register-school" element={<RegisterSchoolPage />} />
          <Route path="/verify-email" element={<VerifyEmailPage />} />
          <Route path="/accept-invite" element={<AcceptInvitePage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/reset-password" element={<ResetPasswordPage />} />

          <Route
            path="/"
            element={
              <RequireAuth>
                <SchoolWorkspaceEntry />
              </RequireAuth>
            }
          />
          <Route
            path="/attendance"
            element={
              <RequireAuth>
                <RequireRole allowedRoles={['SCHOOL_ADMIN']}>
                  <AppShell pageTitle="Daily Attendance">
                    <AttendanceDashboardPage />
                  </AppShell>
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/academic-years"
            element={
              <RequireAuth>
                <RequireRole allowedRoles={['SCHOOL_ADMIN']}>
                  <AppShell pageTitle="Academic Years & Timezone">
                    <AcademicYearsPage />
                  </AppShell>
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/calendar"
            element={
              <RequireAuth>
                <RequireRole allowedRoles={['SCHOOL_ADMIN']}>
                  <AppShell pageTitle="Academic Calendar & Syllabus Shifts">
                    <AcademicCalendarPage />
                  </AppShell>
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/homework"
            element={
              <RequireAuth>
                <RequireRole allowedRoles={['SCHOOL_ADMIN']}>
                  <AppShell pageTitle="Homework & Student Doubts">
                    <HomeworkDoubtsPage />
                  </AppShell>
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/exams"
            element={
              <RequireAuth>
                <RequireRole allowedRoles={['SCHOOL_ADMIN']}>
                  <AppShell pageTitle="Exams & Question Bank">
                    <ExamsAssessmentsPage />
                  </AppShell>
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/classes"
            element={
              <RequireAuth>
                <RequireRole allowedRoles={['SCHOOL_ADMIN']}>
                  <AppShell pageTitle="Classes & Sections">
                    <ClassesSectionsPage />
                  </AppShell>
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/people"
            element={
              <RequireAuth>
                <RequireRole allowedRoles={['SCHOOL_ADMIN']}>
                  <AppShell pageTitle="Student & Teacher Profiles">
                    <PeopleProfilesPage />
                  </AppShell>
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/fees"
            element={
              <RequireAuth>
                <RequireRole allowedRoles={['SCHOOL_ADMIN']}>
                  <AppShell pageTitle="Fees & Receipts">
                    <FeesManagementPage />
                  </AppShell>
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/concerns"
            element={
              <RequireAuth>
                <RequireRole allowedRoles={['SCHOOL_ADMIN']}>
                  <AppShell pageTitle="Concerns & Trust SLA">
                    <ConcernsTrustPage />
                  </AppShell>
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/audit-logs"
            element={
              <RequireAuth>
                <RequireRole allowedRoles={['SCHOOL_ADMIN']}>
                  <AppShell pageTitle="School Audit History">
                    <SchoolAuditPage />
                  </AppShell>
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/platform"
            element={
              <RequireAuth>
                <RequireRole allowedRoles={['SUPER_ADMIN']}>
                  <AppShell pageTitle="Platform Overview">
                    <PlatformHomePage />
                  </AppShell>
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/platform/schools"
            element={
              <RequireAuth>
                <RequireRole allowedRoles={['SUPER_ADMIN']}>
                  <AppShell pageTitle="Schools">
                    <PlatformSchoolsPage />
                  </AppShell>
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/platform/audit-logs"
            element={
              <RequireAuth>
                <RequireRole allowedRoles={['SUPER_ADMIN']}>
                  <AppShell pageTitle="Audit History">
                    <PlatformAuditPage />
                  </AppShell>
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </ErrorBoundary>
  )
}

export default function App() {
  return (
    <ErrorBoundary>
      <BrowserRouter>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </BrowserRouter>
    </ErrorBoundary>
  )
}
