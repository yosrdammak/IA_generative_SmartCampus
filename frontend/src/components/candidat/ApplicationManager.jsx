import { useRef, useState } from 'react'
import { api } from '../../api'
import StatusBadge from '../shared/StatusBadge'
import { APPOINTMENT_LABELS, formatDateTime, localInputToIso, minDateTimeLocal } from './appointmentUtils'
import './candidature.css'

function AppointmentBox({ application, onUpdate }) {
  const [when, setWhen] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [note, setNote] = useState('')
  const [minValue] = useState(() => minDateTimeLocal())
  const appointment = application.appointment || null
  const active = appointment && appointment.status !== 'cancelled'

  async function run(action, successText) {
    setBusy(true)
    setError('')
    setNote('')
    try {
      const result = await action()
      onUpdate({ ...application, appointment: result })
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
    run(() => api.requestAppointment(application.id, iso), 'Demande de rendez-vous envoyée. Statut : en attente de confirmation.')
  }

  function rescheduleAppointment() {
    const { iso, error: dateError } = localInputToIso(when)
    if (dateError) {
      setError(dateError)
      return
    }
    run(() => api.rescheduleAppointment(application.id, iso), 'Rendez-vous reporté. Une nouvelle confirmation sera demandée.')
  }

  function cancelAppointment() {
    run(() => api.cancelAppointment(application.id), 'Rendez-vous annulé.')
  }

  function acceptProposal() {
    run(() => api.acceptAppointmentProposal(application.id), 'Nouveau créneau accepté. Rendez-vous confirmé.')
  }

  return (
    <div className="appointment-box">
      <div className="appointment-box-head">
        <strong>Rendez-vous avec les admissions</strong>
        {appointment ? (
          <StatusBadge status={appointment.status} />
        ) : (
          <span className="muted">Aucun rendez-vous demandé</span>
        )}
      </div>

      {active && (
        <div className="appointment-current">
          <span className="date">{formatDateTime(appointment.scheduled_at)}</span>
          <span className="muted">
            {APPOINTMENT_LABELS[appointment.status] || appointment.status}
            {' · '}Aucun créneau officiel n&apos;est réservé tant que la demande n&apos;est pas confirmée.
          </span>
        </div>
      )}
      {active && appointment?.proposed_at && (
        <div className="appointment-proposal" role="status">
          <div>
            <strong>L&apos;administration propose un autre créneau</strong>
            <span className="date">{formatDateTime(appointment.proposed_at)}</span>
            {appointment.reschedule_note ? (
              <p>Message : {appointment.reschedule_note}</p>
            ) : null}
          </div>
          <button type="button" className="button primary" onClick={acceptProposal} disabled={busy}>
            {busy ? 'Enregistrement…' : 'Accepter ce créneau'}
          </button>
        </div>
      )}
      {appointment?.status === 'cancelled' && (
        <div className="muted" style={{ fontSize: '11px' }}>
          Le rendez-vous précédent a été annulé. Vous pouvez déposer une nouvelle demande.
        </div>
      )}

      <div className="inline-appointment-form">
        <label>
          {active ? 'Nouvelle date et heure souhaitées' : 'Date et heure souhaitées'}
          <input
            type="datetime-local"
            value={when}
            min={minValue}
            onChange={event => setWhen(event.target.value)}
            disabled={busy}
          />
        </label>
        {active ? (
          <div className="appointment-actions">
            <button type="button" className="button primary" onClick={rescheduleAppointment} disabled={busy || !when}>
              {busy ? 'Enregistrement…' : 'Reporter le rendez-vous'}
            </button>
            <button type="button" className="button small-danger" onClick={cancelAppointment} disabled={busy}>
              Annuler le rendez-vous
            </button>
          </div>
        ) : (
          <button type="button" className="button primary" onClick={requestAppointment} disabled={busy || !when}>
            {busy ? 'Envoi…' : appointment?.status === 'cancelled' ? 'Nouvelle demande de rendez-vous' : 'Demander un rendez-vous'}
          </button>
        )}
      </div>

      {error && <div className="action-error" role="alert">{error}</div>}
      {note && <div className="success-box">{note}</div>}
    </div>
  )
}

function QuizBox({ application, onUpdate }) {
  const [quiz, setQuiz] = useState(application.quiz || null)
  const [questions, setQuestions] = useState([])
  const [answers, setAnswers] = useState({})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const submitted = Boolean(quiz?.submitted)

  async function startQuiz() {
    setBusy(true)
    setError('')
    try {
      const data = await api.createQuiz(application.id)
      const nextQuiz = {
        id: data.id,
        score: data.score,
        total: data.total,
        submitted: Boolean(data.submitted),
      }
      setQuiz(nextQuiz)
      setQuestions(data.submitted ? [] : (data.questions || []))
      setAnswers({})
      onUpdate({ ...application, quiz: nextQuiz })
    } catch (err) {
      setError(err.message || 'Impossible de charger le test.')
    } finally {
      setBusy(false)
    }
  }

  async function submitQuiz() {
    if (questions.some((_, index) => answers[index] === undefined)) {
      setError('Répondez à toutes les questions avant de valider.')
      return
    }
    setBusy(true)
    setError('')
    try {
      const payload = questions.map((_, index) => answers[index])
      const result = await api.submitQuiz(quiz.id, payload)
      const nextQuiz = {
        id: quiz.id,
        score: result.score,
        total: result.total,
        submitted: true,
      }
      setQuiz(nextQuiz)
      setQuestions([])
      onUpdate({ ...application, quiz: nextQuiz })
    } catch (err) {
      setError(err.message || 'Impossible de soumettre le test.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="quiz-box">
      <div className="quiz-box-head">
        <div>
          <strong>Test d&apos;orientation (QCM)</strong>
          <small>QCM de démonstration, sans valeur d&apos;admission officielle.</small>
        </div>
        {submitted ? (
          <span className="quiz-score">Score : {quiz.score} / {quiz.total}</span>
        ) : (
          <span className="muted">Non passé</span>
        )}
      </div>
      {submitted ? (
        <div className="success-box">
          Vous avez obtenu {quiz.score} / {quiz.total}. Ce score est visible par l&apos;administration.
        </div>
      ) : questions.length > 0 ? (
        <div className="quiz-questions">
          {questions.map((question, index) => (
            <fieldset key={index}>
              <legend>{index + 1}. {question.question}</legend>
              {question.options.map((option, optionIndex) => (
                <label key={optionIndex}>
                  <input
                    type="radio"
                    name={`quiz-${application.id}-${index}`}
                    checked={answers[index] === optionIndex}
                    onChange={() => setAnswers(current => ({ ...current, [index]: optionIndex }))}
                    disabled={busy}
                  />
                  <span>{option}</span>
                </label>
              ))}
            </fieldset>
          ))}
          <button type="button" className="button primary" onClick={submitQuiz} disabled={busy}>
            {busy ? 'Envoi…' : 'Valider mes réponses'}
          </button>
        </div>
      ) : (
        <button type="button" className="button primary" onClick={startQuiz} disabled={busy}>
          {busy ? 'Chargement…' : 'Passer le test'}
        </button>
      )}
      {error && <div className="action-error" role="alert">{error}</div>}
    </div>
  )
}

export default function ApplicationManager({ data, setData }) {
  const [selected, setSelected] = useState(data.programs[0]?.id || '')
  const [phone, setPhone] = useState('')
  const [consent, setConsent] = useState(false)
  const [feedback, setFeedback] = useState(null)
  const [busy, setBusy] = useState(false)
  const trackerRef = useRef(null)
  const applications = data.applications || []

  async function submit(event) {
    event.preventDefault()
    setFeedback(null)
    if (!consent) {
      setFeedback({ type: 'error', text: 'Le consentement au traitement des données est requis.' })
      return
    }
    setBusy(true)
    try {
      const result = await api.apply(Number(selected), phone.trim())
      setData(current => ({
        ...current,
        applications: [result, ...(current.applications || []).filter(item => item.id !== result.id)],
      }))
      setPhone('')
      setConsent(false)
      setFeedback({ type: 'success', text: 'Votre préinscription a bien été enregistrée. Retrouvez-la dans « Mes préinscriptions & rendez-vous » ci-dessus.' })
      window.setTimeout(() => {
        trackerRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
      }, 60)
    } catch (err) {
      setFeedback({ type: 'error', text: err.message })
    } finally {
      setBusy(false)
    }
  }

  function updateApplication(updated) {
    setData(current => ({
      ...current,
      applications: (current.applications || []).map(item => (item.id === updated.id ? updated : item)),
    }))
  }

  return (
    <>
      <div className="page-intro">
        <p className="eyebrow">PRÉINSCRIPTION</p>
        <h2>Construisez votre<br /><em>prochaine étape.</em></h2>
        <p>Choisissez un programme pour commencer votre dossier. Vous pourrez compléter les informations ensuite.</p>
      </div>

      <section className="applications-tracker" ref={trackerRef}>
        <div className="section-title">
          <div>
            <p className="eyebrow">SUIVI DU DOSSIER</p>
            <h3>Mes préinscriptions &amp; rendez-vous</h3>
          </div>
          <span className="muted">
            {applications.length} préinscription{applications.length > 1 ? 's' : ''}
          </span>
        </div>
        {applications.length === 0 ? (
          <div className="applications-empty">
            Vous n&apos;avez encore aucune préinscription. Enregistrez votre première préinscription avec le formulaire ci-dessous pour pouvoir demander un rendez-vous.
          </div>
        ) : (
          <div className="application-list">
            {applications.map(application => (
              <article className="application-card" key={application.id}>
                <div className="application-card-head">
                  <div>
                    <h4>{application.program_name || `Formation n°${application.program_id}`}</h4>
                    <small>
                      Dossier n°{application.id}
                      {application.program_institution ? ` · ${application.program_institution}` : ''}
                      {' · '}Préinscription enregistrée le {application.created_at ? new Date(application.created_at).toLocaleDateString('fr-FR') : '—'}
                    </small>
                  </div>
                  <div className="application-card-badges">
                    <StatusBadge status={application.status} />
                  </div>
                </div>
                <div className="application-meta">
                  <span>Téléphone : {application.phone || '—'}</span>
                  <span>Statut : préinscription sans décision d&apos;admission</span>
                </div>
                <QuizBox application={application} onUpdate={updateApplication} />
                <AppointmentBox application={application} onUpdate={updateApplication} />
              </article>
            ))}
          </div>
        )}
      </section>

      <div className="application-layout">
        <form className="panel application-form" onSubmit={submit}>
          <div className="form-step">
            <span>01</span>
            <div>
              <h3>{applications.length ? 'Nouvelle préinscription' : 'Votre programme'}</h3>
              <p>Quel parcours souhaitez-vous explorer ?</p>
            </div>
          </div>
          <label>
            Formation
            <select required value={selected} onChange={e => setSelected(e.target.value)}>
              <option value="">Sélectionner une formation</option>
              {data.programs.map(program => (
                <option key={program.id} value={program.id}>{program.institution} · {program.name}</option>
              ))}
            </select>
          </label>
          <label>
            Téléphone
            <input required value={phone} onChange={e => setPhone(e.target.value)} placeholder="+216 20 000 000" />
          </label>
          <label className="consent">
            <input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)} />
            <span>J&apos;accepte le traitement de mes données pour mon orientation et ma candidature.</span>
          </label>
          {feedback && <div className={feedback.type === 'success' ? 'success-box' : 'form-error'}>{feedback.text}</div>}
          <button className="button primary wide" disabled={busy}>
            {busy ? 'Enregistrement…' : 'Enregistrer ma candidature →'}
          </button>
        </form>
        <aside className="application-aside">
          <span className="aside-number">02</span>
          <div className="application-illustration" aria-hidden="true">
            <svg viewBox="0 0 160 112" role="presentation">
              <path className="illustration-glow" d="M35 72c-14-10-15-29-2-39 8-6 18-7 27-3 6-17 29-22 42-10 9 8 11 20 7 30 16-2 30 10 30 26 0 15-12 27-27 27H55c-15 0-27-11-27-26 0-3 1-4 7-5Z" />
              <rect className="illustration-paper" x="55" y="18" width="51" height="66" rx="5" />
              <path className="illustration-line" d="M65 57h31M65 66h24" />
              <circle className="illustration-avatar" cx="81" cy="37" r="8" />
              <path className="illustration-check" d="m111 72 6 6 11-13" />
            </svg>
          </div>
          <h3>Un dossier, étape par étape.</h3>
          <p>Après cette première étape, vous pourrez renseigner votre profil, déposer vos documents et demander un rendez-vous.</p>
          <div className="mini-steps">
            <span className="active">✓</span>
            <span>Profil</span>
            <span>→</span>
            <span>Documents</span>
          </div>
        </aside>
      </div>
    </>
  )
}
