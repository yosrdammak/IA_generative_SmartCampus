import { useState } from 'react'
import { api } from '../../api'
import StatusBadge from '../shared/StatusBadge'
import { APPOINTMENT_LABELS, formatDateTime, localInputToIso, minDateTimeLocal } from './appointmentUtils'
import './candidature.css'

function PreinscriptionAction({ action, onNavigate }) {
  const programs = action.programs || []
  const [programId, setProgramId] = useState(
    action.selected_program_id ? String(action.selected_program_id) : ''
  )
  const [phone, setPhone] = useState(action.phone || '')
  const [consent, setConsent] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [created, setCreated] = useState(null)

  if (!programs.length) {
    return (
      <div className="assistant-action-card">
        <p className="action-error">Aucune formation n&apos;est publiée pour le moment.</p>
      </div>
    )
  }

  async function submit(event) {
    event.preventDefault()
    setError('')
    if (!programId) {
      setError('Choisissez une formation.')
      return
    }
    if (phone.trim().length < 6) {
      setError('Indiquez un numéro de téléphone valide.')
      return
    }
    if (!consent) {
      setError("Le consentement au traitement des données est requis.")
      return
    }
    setBusy(true)
    try {
      const result = await api.apply(Number(programId), phone.trim())
      setCreated(result)
    } catch (err) {
      setError(err.message || 'Préinscription impossible.')
    } finally {
      setBusy(false)
    }
  }

  if (created) {
    return (
      <div className="assistant-action-card success">
        <div className="action-card-head">
          <span className="action-card-icon">✓</span>
          <div>
            <strong>Préinscription enregistrée</strong>
            <p>
              {created.program_name || 'Formation'} · dossier n°{created.id}.
              Cette préinscription ne constitue pas une décision d&apos;admission.
            </p>
          </div>
        </div>
        <div className="action-card-actions">
          {onNavigate && (
            <button type="button" className="button primary" onClick={() => onNavigate('application')}>
              Voir ma candidature et demander un rendez-vous →
            </button>
          )}
        </div>
      </div>
    )
  }

  return (
    <form className="assistant-action-card" onSubmit={submit}>
      <div className="action-card-head">
        <span className="action-card-icon">01</span>
        <div>
          <strong>Préinscription</strong>
          <p>Choisissez votre formation, indiquez votre téléphone et consentez au traitement de vos données.</p>
        </div>
      </div>
      <div className="action-grid">
        <label className="full">
          Formation
          <select value={programId} onChange={event => setProgramId(event.target.value)} required>
            <option value="">Sélectionner une formation</option>
            {programs.map(program => (
              <option key={program.id} value={program.id}>
                {program.institution} · {program.name}
              </option>
            ))}
          </select>
        </label>
        <label className="full">
          Téléphone
          <input
            value={phone}
            onChange={event => setPhone(event.target.value)}
            placeholder="+216 20 000 000"
            required
          />
        </label>
      </div>
      <label className="action-consent">
        <input
          type="checkbox"
          checked={consent}
          onChange={event => setConsent(event.target.checked)}
        />
        <span>J&apos;accepte le traitement de mes données pour mon orientation et ma candidature.</span>
      </label>
      {error && <p className="action-error" role="alert">{error}</p>}
      <div className="action-card-actions">
        <button className="button primary" disabled={busy}>
          {busy ? 'Enregistrement…' : 'Valider ma préinscription →'}
        </button>
      </div>
    </form>
  )
}

function AppointmentAction({ action, onNavigate }) {
  const initialApplications = action.applications || []
  const [applications, setApplications] = useState(initialApplications)
  const [applicationId, setApplicationId] = useState(
    String(action.selected_application_id || initialApplications[0]?.id || '')
  )
  const [when, setWhen] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [note, setNote] = useState('')
  const [minValue] = useState(() => minDateTimeLocal())
  const current = applications.find(item => String(item.id) === String(applicationId))
  const appointment = current?.appointment || null
  const active = appointment && appointment.status !== 'cancelled'

  if (!applications.length) {
    return (
      <div className="assistant-action-card">
        <p className="action-error">Aucune préinscription disponible pour un rendez-vous.</p>
      </div>
    )
  }

  async function perform(actionCall, successText) {
    setBusy(true)
    setError('')
    setNote('')
    try {
      const result = await actionCall()
      setApplications(currentApplications =>
        currentApplications.map(item =>
          item.id === current.id ? { ...item, appointment: result } : item
        )
      )
      setNote(successText)
      setWhen('')
    } catch (err) {
      setError(err.message || 'Opération impossible.')
    } finally {
      setBusy(false)
    }
  }

  function requestAppointment() {
    const { iso, error: dateError } = localInputToIso(when)
    if (dateError) {
      setError(dateError)
      return
    }
    perform(
      () => api.requestAppointment(current.id, iso),
      'Demande de rendez-vous envoyée. Statut : en attente de confirmation.'
    )
  }

  function rescheduleAppointment() {
    const { iso, error: dateError } = localInputToIso(when)
    if (dateError) {
      setError(dateError)
      return
    }
    perform(
      () => api.rescheduleAppointment(current.id, iso),
      'Rendez-vous reporté. Une nouvelle confirmation sera demandée.'
    )
  }

  function cancelAppointment() {
    perform(() => api.cancelAppointment(current.id), 'Rendez-vous annulé.')
  }

  return (
    <div className="assistant-action-card">
      <div className="action-card-head">
        <span className="action-card-icon">02</span>
        <div>
          <strong>Rendez-vous avec les admissions</strong>
          <p>Choisissez la date et l&apos;heure souhaitées. La demande est ensuite confirmée par le service des admissions.</p>
        </div>
      </div>

      {applications.length > 1 && (
        <div className="action-grid">
          <label className="full">
            Préinscription concernée
            <select value={applicationId} onChange={event => { setApplicationId(event.target.value); setNote(''); setError('') }}>
              {applications.map(item => (
                <option key={item.id} value={item.id}>
                  {item.program_name} (dossier n°{item.id})
                </option>
              ))}
            </select>
          </label>
        </div>
      )}

      <div className="appointment-current">
        <strong>{current.program_name}</strong>
        {appointment ? (
          <>
            <StatusBadge status={appointment.status} />
            <span>{formatDateTime(appointment.scheduled_at)}</span>
            <span className="muted">{APPOINTMENT_LABELS[appointment.status] || appointment.status}</span>
          </>
        ) : (
          <span className="muted">Aucun rendez-vous demandé</span>
        )}
      </div>

      <div className="action-grid">
        <label className="full">
          {active ? 'Nouvelle date et heure souhaitées' : 'Date et heure souhaitées'}
          <input
            type="datetime-local"
            value={when}
            min={minValue}
            onChange={event => setWhen(event.target.value)}
            disabled={busy}
          />
        </label>
      </div>

      {error && <p className="action-error" role="alert">{error}</p>}
      {note && <p className="action-note">{note}</p>}

      <div className="action-card-actions">
        {active ? (
          <>
            <button type="button" className="button primary" onClick={rescheduleAppointment} disabled={busy || !when}>
              {busy ? 'Enregistrement…' : 'Reporter le rendez-vous'}
            </button>
            <button type="button" className="button small-danger" onClick={cancelAppointment} disabled={busy}>
              Annuler le rendez-vous
            </button>
          </>
        ) : (
          <button type="button" className="button primary" onClick={requestAppointment} disabled={busy || !when}>
            {busy ? 'Envoi…' : appointment?.status === 'cancelled' ? 'Nouvelle demande de rendez-vous' : 'Demander un rendez-vous'}
          </button>
        )}
        {onNavigate && (
          <button type="button" className="button ghost" onClick={() => onNavigate('application')}>
            Gérer dans Ma candidature
          </button>
        )}
      </div>
    </div>
  )
}

function StatusSummaryAction({ action, onNavigate }) {
  const applications = action.applications || []
  return (
    <div className="assistant-action-card">
      <div className="action-card-head">
        <span className="action-card-icon">✓</span>
        <div>
          <strong>Suivi de votre dossier</strong>
          <p>Préinscriptions enregistrées et état des rendez-vous.</p>
        </div>
      </div>
      <ul className="status-summary-list">
        {applications.map(application => (
          <li key={application.id}>
            <div>
              <strong>{application.program_name}</strong>
              <small>
                Dossier n°{application.id}
                {application.phone ? ` · ${application.phone}` : ''}
              </small>
            </div>
            <div className="status-summary-right">
              <StatusBadge status={application.status} />
              {application.appointment ? (
                <>
                  <StatusBadge status={application.appointment.status} />
                  <small>{formatDateTime(application.appointment.scheduled_at)}</small>
                </>
              ) : (
                <small>Aucun rendez-vous</small>
              )}
            </div>
          </li>
        ))}
      </ul>
      {onNavigate && (
        <div className="action-card-actions">
          <button type="button" className="button ghost" onClick={() => onNavigate('application')}>
            Ouvrir Ma candidature →
          </button>
        </div>
      )}
    </div>
  )
}

export default function AssistantActionCard({ action, onNavigate }) {
  if (!action) return null
  if (action.type === 'preinscription_form') {
    return <PreinscriptionAction action={action} onNavigate={onNavigate} />
  }
  if (action.type === 'appointment_form') {
    return <AppointmentAction action={action} onNavigate={onNavigate} />
  }
  if (action.type === 'status_summary') {
    return <StatusSummaryAction action={action} onNavigate={onNavigate} />
  }
  return null
}
