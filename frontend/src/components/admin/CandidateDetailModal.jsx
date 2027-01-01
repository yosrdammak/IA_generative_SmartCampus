import { useEffect, useMemo, useState } from 'react'
import { api } from '../../api'
import StatusBadge from '../shared/StatusBadge'
import { formatDateTime } from '../candidat/appointmentUtils'
import './adminAppointments.css'

function buildLabelMap(items) {
  const map = {}
  ;(items || []).forEach(item => {
    if (item && item.value !== undefined) map[item.value] = item.label || item.value
  })
  return map
}

function DetailList({ rows }) {
  const visible = rows.filter(row => row.value !== null && row.value !== undefined && row.value !== '')
  if (!visible.length) {
    return <div className="admin-detail-empty">Non renseigné.</div>
  }
  return (
    <dl className="admin-detail-list">
      {visible.map(row => (
        <div key={row.label} style={{ display: 'contents' }}>
          <dt>{row.label}</dt>
          <dd>{row.value}</dd>
        </div>
      ))}
    </dl>
  )
}

function QuizReport({ report }) {
  if (!report) return null
  return (
    <details className="admin-quiz-report">
      <summary>Rapport · {report.percentage}% · {report.level}</summary>
      <p>{report.recommendation}</p>
      <div className="admin-quiz-report-categories">
        {(report.category_scores || []).map(category => (
          <span key={category.category}>
            {category.category} : {category.earned_points}/{category.total_points} ({category.percentage}%)
          </span>
        ))}
      </div>
      <ol>
        {(report.question_results || []).map((answer, index) => (
          <li key={index}>
            <strong>{answer.question}</strong>
            <span>
              {answer.correct
                ? 'Correct'
                : `Réponse donnée : ${answer.selected_answer} · Attendu : ${answer.correct_answer}`}
            </span>
            <small>{answer.explanation}</small>
          </li>
        ))}
      </ol>
    </details>
  )
}

export default function CandidateDetailModal({ application, onClose }) {
  const [detail, setDetail] = useState(null)
  const [options, setOptions] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    Promise.all([api.adminApplication(application.id), api.profileOptions()])
      .then(([applicationDetail, profileOptions]) => {
        if (!active) return
        setDetail(applicationDetail)
        setOptions(profileOptions)
      })
      .catch(err => {
        if (!active) return
        setError(err.message || 'Impossible de charger la fiche du candidat.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [application.id])

  useEffect(() => {
    function onKeyDown(event) {
      if (event.key === 'Escape') onClose?.()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  const maps = useMemo(() => ({
    sections: buildLabelMap(options?.bac_sections),
    subjects: buildLabelMap(options?.subjects),
    learning: buildLabelMap(options?.learning_styles),
  }), [options])

  const candidate = detail?.candidate || {}
  const profile = detail?.profile || null
  const subjectGrades = Object.entries(profile?.subject_grades || {})
  const coreSubjectGrades = Object.entries(profile?.core_subject_grades || {})
  const isDegreeProfile = ['Licence', 'Master'].includes(profile?.academic_level)
  const isPrepaProfile = profile?.academic_level === 'Cycle préparatoire'
  const fmtGrade = value => (value !== null && value !== undefined && value !== '' ? `${value}/20` : null)
  const equivalenceRequests = detail?.equivalence_requests || []
  const quiz = detail?.quiz || null
  const appointment = detail?.appointment || null

  return (
    <div
      className="admin-modal-backdrop"
      role="presentation"
      onClick={event => {
        if (event.target === event.currentTarget) onClose?.()
      }}
    >
      <div className="admin-modal" role="dialog" aria-modal="true" aria-label="Fiche du candidat">
        <div className="admin-modal-header">
          <div>
            <h3>Fiche candidat — dossier n°{application.id}</h3>
            <small>
              {candidate.full_name || application.candidate_name || 'Candidat'}
              {candidate.email || application.candidate_email ? ` · ${candidate.email || application.candidate_email}` : ''}
            </small>
          </div>
          <button type="button" className="button ghost" onClick={onClose}>
            Fermer
          </button>
        </div>

        {loading ? (
          <div className="loading" role="status" aria-live="polite">
            <span />Chargement de la fiche…
          </div>
        ) : error ? (
          <div className="action-error" role="alert">{error}</div>
        ) : (
          <div className="admin-detail-grid">
            <section className="admin-detail-card">
              <h4>Candidature</h4>
              <DetailList
                rows={[
                  { label: 'Formation', value: detail.program_name },
                  { label: 'Établissement', value: detail.program_institution },
                  { label: 'Téléphone', value: detail.phone },
                  { label: 'Date', value: detail.created_at ? new Date(detail.created_at).toLocaleDateString('fr-FR') : null },
                ]}
              />
              <div><StatusBadge status={detail.status} /></div>
            </section>

            <section className="admin-detail-card">
              <h4>Profil du candidat</h4>
              {profile ? (
                <>
                  <DetailList
                    rows={[
                      { label: 'Niveau académique', value: profile.academic_level },
                      { label: 'Section Bac', value: maps.sections[profile.bac_section] || profile.bac_section },
                      { label: 'Année Bac', value: profile.bac_year },
                      { label: 'Moyenne Bac', value: profile.bac_average !== null && profile.bac_average !== undefined ? `${profile.bac_average}/20` : null },
                      { label: 'Style d\'apprentissage', value: maps.learning[profile.learning_style] || profile.learning_style },
                      { label: 'Ville / campus', value: profile.city },
                      { label: 'Budget annuel max', value: profile.max_budget !== null && profile.max_budget !== undefined ? `${profile.max_budget} DT` : null },
                      { label: 'Durée souhaitée', value: profile.study_duration ? `${profile.study_duration} an(s)` : null },
                      { label: 'Langue préférée', value: profile.preferred_language === 'en' ? 'Anglais' : 'Français' },
                      ...(isDegreeProfile ? [
                        { label: 'Diplôme', value: profile.degree_name },
                        { label: 'Faculté / Université / École', value: profile.institution },
                        { label: 'Année d’obtention', value: profile.degree_year },
                        { label: 'Moyenne du diplôme', value: fmtGrade(profile.degree_average) },
                      ] : []),
                      ...(isPrepaProfile ? [
                        { label: 'Filière de prépa', value: profile.prepa_track },
                        { label: 'Année du concours', value: profile.concours_year },
                        { label: 'Moyenne au concours', value: fmtGrade(profile.concours_average) },
                        { label: 'Rang au concours', value: profile.concours_rank },
                      ] : []),
                      { label: 'Matière optionnelle', value: profile.optional_subject_name },
                      { label: 'Centres d\'intérêt', value: profile.interests },
                      { label: 'Objectifs', value: profile.goals },
                    ]}
                  />
                  {coreSubjectGrades.length > 0 && (
                    <div>
                      <small>Matières de base</small>
                      <ul className="admin-detail-score-list">
                        {coreSubjectGrades.map(([subject, grade]) => (
                          <li key={subject}>{subject} : {grade}/20</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {subjectGrades.length > 0 && (
                    <div>
                      <small>Notes par matière</small>
                      <ul className="admin-detail-score-list">
                        {subjectGrades.map(([subject, grade]) => (
                          <li key={subject}>{maps.subjects[subject] || subject} : {grade}/20</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </>
              ) : (
                <div className="admin-detail-empty">Aucun profil renseigné.</div>
              )}
            </section>

            <section className="admin-detail-card">
              <h4>Demande d&apos;équivalence</h4>
              {equivalenceRequests.length === 0 ? (
                <div className="admin-detail-empty">Aucune demande d&apos;équivalence déposée.</div>
              ) : (
                equivalenceRequests.map(request => (
                  <div className="admin-detail-item" key={request.id}>
                    <strong>{request.program?.name || 'Formation'}</strong>
                    <span>{request.status_label || request.status}</span>
                    {request.decision_label ? <span>{request.decision_label}</span> : null}
                    {request.origin_institution || request.origin_program ? (
                      <small>
                        Origine : {[request.origin_institution, request.origin_program].filter(Boolean).join(' · ')}
                      </small>
                    ) : null}
                    {request.requested_level || request.admitted_level ? (
                      <small>
                        Niveau demandé : {request.requested_level || '—'}
                        {request.admitted_level ? ` · Niveau admis : ${request.admitted_level}` : ''}
                      </small>
                    ) : null}
                    {request.decision_comment ? <small>Avis : {request.decision_comment}</small> : null}
                    <small>
                      {request.subject_count} matière{request.subject_count !== 1 ? 's' : ''}
                      {request.submitted_at ? ` · Déposée le ${formatDateTime(request.submitted_at)}` : ''}
                    </small>
                  </div>
                ))
              )}
            </section>

            <section className="admin-detail-card admin-detail-card--wide">
              <h4>Résultat du QCM</h4>
              {!quiz ? (
                <div className="admin-detail-empty">Le candidat n&apos;a pas encore passé le test.</div>
              ) : quiz.submitted ? (
                <>
                  <div className="admin-quiz-score">{quiz.score} / {quiz.total}</div>
                  <DetailList
                    rows={[
                      { label: 'Orientation testée', value: quiz.orientation },
                      { label: 'Passé le', value: quiz.submitted_at ? formatDateTime(quiz.submitted_at) : null },
                    ]}
                  />
                  <QuizReport report={quiz.report} />
                  <small>Évaluation indicative, sans valeur de décision officielle.</small>
                </>
              ) : (
                <div className="admin-detail-empty">Test commencé mais pas encore soumis.</div>
              )}
            </section>

            <section className="admin-detail-card">
              <h4>Rendez-vous</h4>
              {!appointment ? (
                <div className="admin-detail-empty">Aucun rendez-vous demandé.</div>
              ) : (
                <>
                  <div><StatusBadge status={appointment.status} /></div>
                  <DetailList
                    rows={[
                      { label: 'Date demandée', value: formatDateTime(appointment.scheduled_at) },
                      { label: 'Créneau proposé', value: appointment.proposed_at ? formatDateTime(appointment.proposed_at) : null },
                      { label: 'Message', value: appointment.reschedule_note },
                    ]}
                  />
                </>
              )}
            </section>
          </div>
        )}
      </div>
    </div>
  )
}
