import StatusBadge from '../shared/StatusBadge'
import { formatDateTime } from '../candidat/appointmentUtils'
import './adminAppointments.css'

function QuizCell({ quiz }) {
  if (!quiz) return '—'
  if (!quiz.submitted) return <small>QCM en cours</small>
  return (
    <>
      <strong>{quiz.score} / {quiz.total}</strong>
      <small>Score QCM</small>
    </>
  )
}

function EquivalenceCell({ requests }) {
  const latest = Array.isArray(requests) && requests.length ? requests[0] : null
  if (!latest) return '—'
  return (
    <>
      <strong>{latest.status_label || latest.status}</strong>
      {latest.decision_label ? <small>{latest.decision_label}</small> : null}
    </>
  )
}

export default function CandidateTable({ applications = [], onSelect }) {
  if (!applications.length) {
    return <div className="empty"><span>○</span><p>Aucune candidature à afficher.</p></div>
  }
  return (
    <div className="admin-table-wrap">
      <table className="admin-data-table">
        <thead>
          <tr>
            <th>ID</th>
            <th>Candidat</th>
            <th>Formation</th>
            <th>Téléphone</th>
            <th>Rendez-vous</th>
            <th>Équivalence</th>
            <th>QCM</th>
            <th>Statut</th>
            <th>Date</th>
            {onSelect && <th>Détails</th>}
          </tr>
        </thead>
        <tbody>
          {applications.map(application => (
            <tr key={application.id}>
              <td data-label="ID">{application.id}</td>
              <td data-label="Candidat">
                {application.candidate_name || application.candidate_email ? (
                  <>
                    <strong>{application.candidate_name || '—'}</strong>
                    <small>{application.candidate_email}</small>
                  </>
                ) : '—'}
              </td>
              <td data-label="Formation">
                {application.program_name || `Programme n°${application.program_id}`}
                {application.program_institution ? ` (${application.program_institution})` : ''}
              </td>
              <td data-label="Téléphone">{application.phone || '—'}</td>
              <td data-label="Rendez-vous">
                {application.appointment ? (
                  <>
                    <StatusBadge status={application.appointment.status} />
                    <small>{formatDateTime(application.appointment.scheduled_at)}</small>
                    {application.appointment.proposed_at ? (
                      <small className="admin-proposal-note">
                        Proposition : {formatDateTime(application.appointment.proposed_at)}
                      </small>
                    ) : null}
                  </>
                ) : '—'}
              </td>
              <td data-label="Équivalence"><EquivalenceCell requests={application.equivalence_requests} /></td>
              <td data-label="QCM"><QuizCell quiz={application.quiz} /></td>
              <td data-label="Statut"><StatusBadge status={application.status} /></td>
              <td data-label="Date">
                {application.created_at
                  ? new Date(application.created_at).toLocaleDateString('fr-FR')
                  : '—'}
              </td>
              {onSelect && (
                <td data-label="Détails">
                  <div className="admin-row-actions">
                    <button
                      type="button"
                      className="button ghost"
                      onClick={() => onSelect(application)}
                    >
                      Voir la fiche
                    </button>
                  </div>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
