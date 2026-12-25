// Root landing shell for the SchoolSync LMS web client.

import './App.css'

function App() {
  return (
    <main className="app-shell">
      <header className="hero-header">
        <span className="eyebrow">Multi-Tenant School LMS</span>
        <h1>SchoolSync LMS</h1>
        <p className="subtitle">
          School management and learning platform for Classes 1–12 with strict
          school-level data isolation.
        </p>
      </header>

      <section className="status-card" aria-label="System Status">
        <h2>System Status</h2>
        <p className="status-row">
          <span className="status-dot" aria-hidden="true" />
          <span>
            Backend API: <strong>Not connected yet</strong> (will connect in
            Step 5)
          </span>
        </p>
        <p className="roles-text">
          Planned Roles: Super Admin · School Admin · Teacher · Student
        </p>
      </section>
    </main>
  )
}

export default App
