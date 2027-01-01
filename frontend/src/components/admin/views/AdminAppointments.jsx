import { Fragment, useEffect, useState } from 'react'
import { api } from '../../../api'
import StatusBadge from '../../shared/StatusBadge'
import {
  APPOINTMENT_LABELS,
  formatDateTime,
  localInputToIso,
  minDateTimeLocal,
} from '../../candidat/appointmentUtils'
import '../adminAppointments.css'

const FILTERS = [
  { id: '', label: 'Tous' },
  { id: 'requested', label: 'En attente' },
  { id: 'confirmed', label: 'Confirmés' },
  { id: 'completed', label: 'Terminés' },
  { id: 'cancelled', label: 'Annulés' },
]

export default function AdminAppointments({ addToast }) {
  const [appointments, setAppointments] = useState([])
  const [filter, setFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState(null)
  const [rescheduleId, setRescheduleId] = useState(null)
  const [rescheduleWhen, setRescheduleWhen] = useState('')
  const [rescheduleNote, setRescheduleNote] = useState('')
  const [rescheduleError, setRescheduleError] = useState('')
  const [minValue] = useState(() => minDateTimeLocal())

  async function load(status = filter) {
    setLoading(true)
    try {
      const items = await api.adminAppointments(status || undefined)
      setAppointments(Array.isArray(items) ? items : [])
    } catch (err) {
      addToast?.(err.message || 'Impossible de charger les rendez-vous.', 'error')
      setAppointments([])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load(filter)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filter])

  async function updateStatus(appointment, status) {
    setBusyId(appointment.id)
    try {
      const updated = await api.updateAdminAppointment(appointment.id, { status })
      setAppointments(current => {
        const next = current.map(item => (item.id === updated.id ? updated : item))
        return filter ? next.filter(item => item.status === filter) : next
      })
      addToast?.(
        status === 'confirmed'
          ? 'Rendez-vous confirmé.'
          : status === 'completed'
            ? 'Rendez-vous marqué comme terminé.'
            : status === 'cancelled'
              ? 'Rendez-vous annulé.'
              : 'Rendez-vous remis en attente.',
        'success'
      )
    } catch (err) {
      addToast?.(err.message || 'Mise à jour impossible.', 'error')
    } finally {
      setBusyId(null)
    }
  }

  function openReschedule(appointment) {
    setRescheduleId(appointment.id)
    setRescheduleWhen('')
    setRescheduleNote('')
    setRescheduleError('')
  }

  function closeReschedule() {
    setRescheduleId(null)
    setRescheduleWhen('')
    setRescheduleNote('')
    setRescheduleError('')
  }

  async function submitReschedule(appointment) {
    const { iso, error } = localInputToIso(rescheduleWhen)
    if (error) {
      setRescheduleError(error)
      return
    }
    setBusyId(appointment.id)
    setRescheduleError('')
    try {
      const updated = await api.adminRescheduleAppointment(appointment.id, {
        scheduled_at: iso,
        note: rescheduleNote.trim() || null,
      })
      setAppointments(current => current.map(item => (item.id === updated.id ? updated : item)))
      addToast?.('Nouveau créneau proposé au candidat.', 'success')
      closeReschedule()
    } catch (err) {
      setRescheduleError(err.message || 'Proposition de créneau impossible.')
    } finally {
      setBusyId(null)
    }
  }

  const pendingCount = appointments.filter(item => item.status === 'requested').length

  return (
    <div className="admin-view-enter">
      <div className="admin-topbar">
        <h2 className="admin-topbar-title">Demandes de rendez-vous</h2>
        <div className="admin-topbar-actions">
          <span style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>
            {appointments.length} rendez-vous · {pendingCount} en attente
          </span>
        </div>
      </div>

      <div className="admin-filter-row">
        {FILTERS.map(item => (
          <button
            key={item.id || 'all'}
            type="button"
            className={`admin-filter-chip${filter === item.id ? ' active' : ''}`}
            onClick={() => setFilter(item.id)}
          >
            {item.label}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="loading" role="status" aria-live="polite">
          <span />Chargement des rendez-vous…
        </div>
      ) : appointments.length === 0 ? (
        <div className="admin-empty">Aucun rendez-vous à afficher pour ce filtre.</div>
      ) : (
        <div className="admin-table-wrap">
          <table className="admin-data-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Candidat</th>
                <th>Formation</th>
                <th>Date souhaitée</th>
                <th>Statut</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {appointments.map(appointment => {
                const canReschedule = appointment.status === 'requested' || appointment.status === 'confirmed'
                return (
                  <Fragment key={appointment.id}>
                    <tr>
                      <td data-label="ID">{appointment.id}</td>
                      <td data-label="Candidat">
                        <strong>{appointment.candidate?.full_name || '—'}</strong>
                        <small>{appointment.candidate?.email || `Candidat n°${appointment.candidate?.id}`}</small>
                        <small>{appointment.phone || ''}</small>
                      </td>
                      <td data-label="Formation">
                        {appointment.program?.name}
                        <small>{appointment.program?.institution} · Dossier n°{appointment.application_id}</small>
                      </td>
                      <td data-label="Date souhaitée">
                        {formatDateTime(appointment.scheduled_at)}
                        <small>{APPOINTMENT_LABELS[appointment.status] || appointment.status}</small>
                        {appointment.proposed_at ? (
                          <small className="admin-proposal-note">
                            Créneau proposé : {formatDateTime(appointment.proposed_at)}
                            {appointment.reschedule_note ? ` — ${appointment.reschedule_note}` : ''}
                          </small>
                        ) : null}
                      </td>
                      <td data-label="Statut"><StatusBadge status={appointment.status} /></td>
                      <td data-label="Actions">
                        <div className="admin-appointment-actions">
                          {appointment.status === 'requested' && (
                            <>
                              <button
                                type="button"
                                className="button primary"
                                disabled={busyId === appointment.id}
                                onClick={() => updateStatus(appointment, 'confirmed')}
                              >
                                Confirmer
                              </button>
                              <button
                                type="button"
                                className="button ghost"
                                disabled={busyId === appointment.id}
                                onClick={() => updateStatus(appointment, 'cancelled')}
                              >
                                Annuler
                              </button>
                            </>
                          )}
                          {appointment.status === 'confirmed' && (
                            <>
                              <button
                                type="button"
                                className="button primary"
                                disabled={busyId === appointment.id}
                                onClick={() => updateStatus(appointment, 'completed')}
                              >
                                Terminer
                              </button>
                              <button
                                type="button"
                                className="button ghost"
                                disabled={busyId === appointment.id}
                                onClick={() => updateStatus(appointment, 'cancelled')}
                              >
                                Annuler
                              </button>
                            </>
                          )}
                          {canReschedule && (
                            <button
                              type="button"
                              className="button ghost"
                              disabled={busyId === appointment.id}
                              onClick={() =>
                                rescheduleId === appointment.id
                                  ? closeReschedule()
                                  : openReschedule(appointment)
                              }
                            >
                              {rescheduleId === appointment.id
                                ? 'Fermer'
                                : 'Proposer un autre créneau'}
                            </button>
                          )}
                          {(appointment.status === 'cancelled' || appointment.status === 'completed') && (
                            <button
                              type="button"
                              className="button ghost"
                              disabled={busyId === appointment.id}
                              onClick={() => updateStatus(appointment, 'requested')}
                            >
                              Rouvrir
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                    {rescheduleId === appointment.id && (
                      <tr className="admin-reschedule-row">
                        <td colSpan={6}>
                          <div className="admin-reschedule-form">
                            <div>
                              <strong>Proposer un changement de créneau à {appointment.candidate?.full_name || 'ce candidat'}</strong>
                              <small>
                                Le candidat verra la proposition et pourra l&apos;accepter ; le rendez-vous restera en attente tant qu&apos;il n&apos;a pas accepté.
                              </small>
                            </div>
                            <div className="admin-reschedule-fields">
                              <label>
                                Nouveau créneau
                                <input
                                  type="datetime-local"
                                  value={rescheduleWhen}
                                  min={minValue}
                                  onChange={event => setRescheduleWhen(event.target.value)}
                                  disabled={busyId === appointment.id}
                                />
                              </label>
                              <label>
                                Message (optionnel)
                                <input
                                  type="text"
                                  value={rescheduleNote}
                                  maxLength={500}
                                  placeholder="Ex. : responsable indisponible à cette heure"
                                  onChange={event => setRescheduleNote(event.target.value)}
                                  disabled={busyId === appointment.id}
                                />
                              </label>
                              <button
                                type="button"
                                className="button primary"
                                disabled={busyId === appointment.id || !rescheduleWhen}
                                onClick={() => submitReschedule(appointment)}
                              >
                                {busyId === appointment.id ? 'Envoi…' : 'Envoyer la proposition'}
                              </button>
                            </div>
                            {rescheduleError && (
                              <div className="action-error" role="alert">{rescheduleError}</div>
                            )}
                          </div>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
