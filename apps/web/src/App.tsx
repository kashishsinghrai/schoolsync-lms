// Root router configuring route-level lazy loading inside the root ErrorBoundary and AppShell.

import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppShell } from './components/layout/AppShell'
import { Card, CardBody, ErrorBoundary, Skeleton } from './components/ui'

const AdminSetupPlaceholderPage = lazy(() => import('./routes/AdminSetupPlaceholderPage'))

function RouteLoadingFallback() {
  return (
    <Card>
      <CardBody>
        <Skeleton lines={4} label="Loading admin view" />
      </CardBody>
    </Card>
  )
}

export function AppRoutes() {
  return (
    <AppShell pageTitle="Workspace Overview">
      <ErrorBoundary>
        <Suspense fallback={<RouteLoadingFallback />}>
          <Routes>
            <Route path="/" element={<AdminSetupPlaceholderPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </ErrorBoundary>
    </AppShell>
  )
}

export default function App() {
  return (
    <ErrorBoundary>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </ErrorBoundary>
  )
}
