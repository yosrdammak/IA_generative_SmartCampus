import { useEffect, useState } from 'react'
import Sidebar from '../Sidebar'
import Toast, { useToast } from './Toast'
import AdminDashboard from './views/AdminDashboard'
import AdminFilieres from './views/AdminFilieres'
import AdminDocuments from './views/AdminDocuments'
import AdminRagStatus from './views/AdminRagStatus'
import AdminEquivalences from './views/AdminEquivalences'
import AdminAppointments from './views/AdminAppointments'
import AdminQuizzes from './views/AdminQuizzes'
import CandidateTable from './CandidateTable'
import CandidateDetailModal from './CandidateDetailModal'
import { api } from '../../api'
import './admin.css'

const ADMIN_NAV = [
  { id: 'dashboard',    label: "Vue d'ensemble",     icon: 'home'   },
  { id: 'filieres',     label: 'Filières & Parcours', icon: 'layers' },
  { id: 'documents',    label: 'Documents RAG',        icon: 'file'   },
  { id: 'rag',          label: 'Statut RAG & Éval.',   icon: 'spark'  },
  { id: 'candidatures', label: 'Candidatures',          icon: 'check'  },
  { id: 'quizzes',      label: 'QCM reçus',               icon: 'check'  },
  { id: 'appointments', label: 'Rendez-vous',            icon: 'calendar' },
  { id: 'equivalences', label: 'Équivalences',          icon: 'file'   },
]

const TODAY_LABEL = new Intl.DateTimeFormat('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }).format(new Date()).toUpperCase()

const VIEW_TITLES = {
  dashboard:    "Vue d'ensemble",
  filieres:     'Filières & Parcours',
  documents:    'Documents RAG',
  rag:          'Statut RAG & Évaluation',
  candidatures: 'Candidatures',
  quizzes:      'Résultats des QCM personnalisés',
  appointments: 'Rendez-vous',
  equivalences: 'Équivalences académiques',
}

function isSameLocalDay(iso) {
  if (!iso) return false
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return false
  const now = new Date()
  return (
    date.getFullYear() === now.getFullYear()
    && date.getMonth() === now.getMonth()
    && date.getDate() === now.getDate()
  )
}

function AdminCandidatures({ addToast }) {
  const [applications, setApplications] = useState([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState('all')
  const [selected, setSelected] = useState(null)

  useEffect(() => {
    api.dashboard()
      .then(data => setApplications(Array.isArray(data?.applications) ? data.applications : []))
      .catch(err => {
        addToast?.(err.message || 'Impossible de charger les candidatures.', 'error')
        setApplications([])
      })
      .finally(() => setLoading(false))
  }, [addToast])

  if (loading) {
    return (
      <div className="loading" role="status" aria-live="polite">
        <span />Chargement des candidatures…
      </div>
    )
  }

  const todayApplications = applications
    .filter(application => (
      application.appointment
      && application.appointment.status !== 'cancelled'
      && isSameLocalDay(application.appointment.scheduled_at)
    ))
    .sort((a, b) => new Date(a.appointment.scheduled_at) - new Date(b.appointment.scheduled_at))

  const visibleApplications = filter === 'today' ? todayApplications : applications

  return (
    <div className="admin-view-enter">
      <div className="admin-topbar">
        <h2 className="admin-topbar-title">Candidatures reçues</h2>
        <div className="admin-topbar-actions">
          <span style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>
            {applications.length} candidature{applications.length !== 1 ? 's' : ''} · {todayApplications.length} rendez-vous aujourd&apos;hui
          </span>
        </div>
      </div>

      <div className="admin-filter-row">
        <button
          type="button"
          className={`admin-filter-chip${filter === 'all' ? ' active' : ''}`}
          onClick={() => setFilter('all')}
        >
          Tous
        </button>
        <button
          type="button"
          className={`admin-filter-chip${filter === 'today' ? ' active' : ''}`}
          onClick={() => setFilter('today')}
        >
          Aujourd&apos;hui ({todayApplications.length})
        </button>
      </div>

      <div className="panel" style={{ padding: '1rem' }}>
        {filter === 'today' && visibleApplications.length === 0 ? (
          <div className="admin-empty">Aucun rendez-vous prévu aujourd&apos;hui.</div>
        ) : (
          <CandidateTable applications={visibleApplications} onSelect={setSelected} />
        )}
      </div>

      {selected && (
        <CandidateDetailModal
          application={selected}
          onClose={() => setSelected(null)}
        />
      )}
    </div>
  )
}

const ADMIN_HEADER_ICONS = {
  home: <><path d="m3 10 6-7 6 7" /><path d="M5 9v7h8V9M8 16v-4h3v4" /></>,
  layers: <><rect x="2" y="12" width="14" height="4" rx="1" /><rect x="2" y="7" width="14" height="4" rx="1" /><rect x="2" y="2" width="14" height="4" rx="1" /></>,
  file: <><path d="M11 2H5a1 1 0 0 0-1 1v12a1 1 0 0 0 1 1h8a1 1 0 0 0 1-1V6Z" /><path d="M11 2v4h4" /></>,
  spark: <path d="M9 2.5 10.7 7.3 15.5 9l-4.8 1.7L9 15.5l-1.7-4.8L2.5 9l4.8-1.7L9 2.5Z" />,
  check: <><path d="M9 2.5 14.5 5v4.2c0 3.2-2.2 5.5-5.5 7.3-3.3-1.8-5.5-4.1-5.5-7.3V5L9 2.5Z" /><path d="m6.5 9 1.7 1.7L11.8 7" /></>,
  calendar: <><rect x="3" y="4" width="12" height="11" rx="1.5" /><path d="M3 7.5h12M6.5 2.5v3M11.5 2.5v3" /></>,
}

function AdminHeaderIcon({ name }) {
  return (
    <svg className="ui-icon" width="21" height="21" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {ADMIN_HEADER_ICONS[name] || ADMIN_HEADER_ICONS.home}
    </svg>
  )
}

export default function AdminShell({ user, theme, toggle, logout }) {
  const [view, setView] = useState('dashboard')
  const [collapsed, setCollapsed] = useState(() => window.innerWidth < 1024)
  const { toasts, addToast, dismiss } = useToast()

  function renderView() {
    switch (view) {
      case 'dashboard':    return <AdminDashboard addToast={addToast} onNavigate={setView} />
      case 'filieres':     return <AdminFilieres addToast={addToast} />
      case 'documents':    return <AdminDocuments addToast={addToast} />
      case 'rag':          return <AdminRagStatus addToast={addToast} />
      case 'candidatures': return <AdminCandidatures addToast={addToast} />
      case 'quizzes':      return <AdminQuizzes addToast={addToast} />
      case 'appointments': return <AdminAppointments addToast={addToast} />
      case 'equivalences': return <AdminEquivalences addToast={addToast} />
      default:             return <AdminDashboard addToast={addToast} />
    }
  }

  return (
    <div className="admin-layout app-shell">
      <Sidebar
        items={ADMIN_NAV}
        activeView={view}
        onNavigate={setView}
        onLogout={logout}
        collapsed={collapsed}
        onCollapseChange={setCollapsed}
        sectionLabel="ESPACE ADMIN"
      />

      <div className="admin-workspace">
        {/* Page header — même boîte que l’espace candidat */}
        <header className="app-header admin-app-header">
          <div className="app-header-title">
            <span className="app-header-icon" aria-hidden="true">
              <AdminHeaderIcon name={ADMIN_NAV.find(item => item.id === view)?.icon || 'home'} />
            </span>
            <div className="app-header-copy">
              <p className="date-label">{TODAY_LABEL}</p>
              <h1>{VIEW_TITLES[view] ?? 'Administration'}</h1>
            </div>
          </div>
          <div className="header-actions">
            <div className="header-tools">
              <button type="button" className="icon-button" onClick={toggle} aria-label="Changer de thème">
                {theme === 'light' ? (
                  <svg width="19" height="19" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M14.5 11.8A6 6 0 0 1 6.2 3.5 6.5 6.5 0 1 0 14.5 11.8Z" /></svg>
                ) : (
                  <svg width="19" height="19" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><circle cx="9" cy="9" r="3" /><path d="M9 1v2m0 12v2M1 9h2m12 0h2M3.3 3.3l1.4 1.4m8.6 8.6 1.4 1.4m0-11.4-1.4 1.4M4.7 13.3l-1.4 1.4" /></svg>
                )}
              </button>
              <button type="button" className="notification" aria-label="Notifications" title="Notifications">
                <svg width="19" height="19" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M4 11h10l-1.2-1.7V6a3.8 3.8 0 0 0-7.6 0v3.3L4 11Zm4.2 2a1.1 1.1 0 0 0 1.6 0" /></svg>
                <i />
              </button>
            </div>
            <span className="header-divider" aria-hidden="true" />
            <div className="profile-trigger" title="Administration">
              <span className="avatar">{user?.full_name?.slice(0, 1).toUpperCase() || 'A'}</span>
              <span className="profile-trigger-copy">
                <strong>{user?.full_name?.split(' ')[0] || 'Admin'}</strong>
                <small>Administration · Espace admin</small>
              </span>
            </div>
          </div>
        </header>

        {/* Vue active */}
        {renderView()}
      </div>

      {/* Toast notifications */}
      <Toast toasts={toasts} onDismiss={dismiss} />
    </div>
  )
}
