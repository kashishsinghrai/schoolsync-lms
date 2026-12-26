// Authenticated School Admin landing workspace showing verified account and school summary.

import { useAuth } from '../auth/useAuth'
import { Alert, Badge, Card, CardBody, CardHeader } from '../components/ui'
import { formatRoleLabel, formatSchoolStatusLabel } from '../utils/labels'

export default function SchoolAdminHomePage() {
  const { user, school } = useAuth()
  const statusMeta = formatSchoolStatusLabel(school?.status)

  return (
    <div className="vs-stack">
      {school && school.status !== 'APPROVED' ? (
        <Alert
          variant="warning"
          title="School registration status"
          message={`Your school registration is currently ${statusMeta.label.toLowerCase()}. Some features remain unavailable until your school is approved.`}
        />
      ) : null}

      <div className="vs-grid-2">
        <Card>
          <CardHeader
            title="Your Account"
            subtitle="Signed-in administrator profile for this school."
            actions={<Badge variant="success">Active</Badge>}
          />
          <CardBody>
            <ul className="vs-kv-list">
              <li className="vs-kv-row">
                <span>Full Name</span>
                <span>{user?.full_name ?? '—'}</span>
              </li>
              <li className="vs-kv-row">
                <span>Role</span>
                <span>{formatRoleLabel(user?.role)}</span>
              </li>
              <li className="vs-kv-row">
                <span>Email</span>
                <span>{user?.email ?? 'Not set'}</span>
              </li>
            </ul>
          </CardBody>
        </Card>

        <Card>
          <CardHeader
            title="School Details"
            subtitle="Registered school information for your workspace."
            actions={<Badge variant={statusMeta.variant}>{statusMeta.label}</Badge>}
          />
          <CardBody>
            <ul className="vs-kv-list">
              <li className="vs-kv-row">
                <span>School Name</span>
                <span>{school?.name ?? '—'}</span>
              </li>
              <li className="vs-kv-row">
                <span>School Code</span>
                <span className="tabular-nums">{school?.code ?? '—'}</span>
              </li>
              <li className="vs-kv-row">
                <span>Status</span>
                <span>{statusMeta.label}</span>
              </li>
            </ul>
          </CardBody>
        </Card>
      </div>
    </div>
  )
}
