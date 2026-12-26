// Initial PR 4A landing route verifying strict TypeScript, VidyaSetu primitives, and portal scope.

import { Alert, Badge, Card, CardBody, CardHeader, Table, type TableColumn } from '../components/ui'
import { getWebConfig } from '../config/env'

interface PhaseDeliverable {
  id: string
  area: string
  status: string
  detail: string
}

const DELIVERABLE_COLUMNS: readonly TableColumn<PhaseDeliverable>[] = [
  { key: 'area', header: 'Capability', render: (row) => row.area },
  {
    key: 'status',
    header: 'State',
    render: (row) => (
      <Badge variant={row.status === 'Ready' ? 'success' : 'neutral'}>{row.status}</Badge>
    ),
  },
  { key: 'detail', header: 'Implementation Note', render: (row) => row.detail },
]

const FOUNDATION_ROWS: readonly PhaseDeliverable[] = [
  {
    id: 'ts',
    area: 'Strict TypeScript & Vite',
    status: 'Ready',
    detail: 'Migrated React client to strict TypeScript with ESLint unsafe-HTML guards.',
  },
  {
    id: 'fonts',
    area: 'Self-hosted VidyaSetu Fonts',
    status: 'Ready',
    detail: 'Plus Jakarta Sans and Noto Sans Devanagari bundled locally with strict CSP.',
  },
  {
    id: 'auth',
    area: 'Admin & Platform Authentication',
    status: 'PR 4B Next',
    detail: 'Login, cookie refresh with CSRF, and role route guards arrive in PR 4B.',
  },
]

export default function AdminSetupPlaceholderPage() {
  const { apiBaseUrl } = getWebConfig()

  return (
    <div className="vs-stack">
      <Alert
        variant="info"
        title="School & Platform Admin Web Workspace"
        message="This web console is built for School Administrators and Platform Administrators. Teachers, parents, and students sign in through the mobile app."
      />

      <div className="vs-grid-2">
        <Card>
          <CardHeader
            title="Environment Configuration"
            subtitle="Runtime values parsed cleanly from build-time Vite environment variables."
            actions={<Badge variant="success">Verified</Badge>}
          />
          <CardBody>
            <ul className="vs-kv-list">
              <li className="vs-kv-row">
                <span>API Target</span>
                <span className="tabular-nums">{apiBaseUrl || '/api (Vite dev proxy)'}</span>
              </li>
              <li className="vs-kv-row">
                <span>Supported Web Roles</span>
                <span>School Admin, Platform Admin</span>
              </li>
              <li className="vs-kv-row">
                <span>UI Primitives & Shell</span>
                <span>VidyaSetu tokens active</span>
              </li>
            </ul>
          </CardBody>
        </Card>

        <Card>
          <CardHeader
            title="Security & Isolation Controls"
            subtitle="Frontend safeguards active from initial workspace setup."
          />
          <CardBody>
            <p className="vs-muted">
              Tokens never touch browser storage, external font CDNs are removed under strict CSP
              headers, and unbuilt modules remain hidden so administrators never encounter dead
              navigation links.
            </p>
          </CardBody>
        </Card>
      </div>

      <Card>
        <CardHeader
          title="Phase 4 Foundation Status"
          subtitle="PR 4A delivers the typed shell, design primitives, and automated CI checks."
        />
        <CardBody>
          <Table
            caption="Phase 4 PR 4A deliverables"
            columns={DELIVERABLE_COLUMNS}
            rows={FOUNDATION_ROWS}
            getRowKey={(row) => row.id}
          />
        </CardBody>
      </Card>
    </div>
  )
}
