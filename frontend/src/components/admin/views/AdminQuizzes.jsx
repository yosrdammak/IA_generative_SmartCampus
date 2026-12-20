import { useEffect, useState } from 'react'
import { api } from '../../../api'
import '../admin.css'

function formatDate(value) {
  if (!value) return 'Non soumis'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString('fr-FR')
}

export default function AdminQuizzes({ addToast }) {
  const [quizzes, setQuizzes] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    api.adminQuizzes()
      .then(items => {
        if (active) setQuizzes(Array.isArray(items) ? items : [])
      })
      .catch(error => {
        if (!active) return
        addToast?.(error.message || 'Impossible de charger les résultats des QCM.', 'error')
        setQuizzes([])
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => { active = false }
  }, [addToast])

  return (
    <div className="admin-view-enter">
      <div className="admin-topbar">
        <h2 className="admin-topbar-title">Résultats des QCM personnalisés</h2>
        <span style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>
          {quizzes.length} évaluation{quizzes.length === 1 ? '' : 's'}
        </span>
      </div>
      {loading ? (
        <div className="loading" role="status"><span />Chargement des résultats…</div>
      ) : quizzes.length === 0 ? (
        <div className="admin-empty">Aucun résultat de QCM reçu pour le moment.</div>
      ) : (
        <div className="admin-quizzes-list">
          {quizzes.map(item => (
            <article className="panel admin-quiz-card" key={item.id}>
              <div className="admin-quiz-heading">
                <div>
                  <p className="eyebrow">{item.institution || 'Orientation libre'} · {item.orientation}</p>
                  <h3>{item.candidate?.full_name || 'Candidat'}</h3>
                  <span>{item.candidate?.email || '—'}</span>
                </div>
                <strong className="admin-quiz-score">
                  {item.score === null ? 'En attente' : `${item.score} / ${item.total}`}
                </strong>
              </div>
              <div className="admin-quiz-meta">
                <span>Profil : {item.profile?.academic_level || 'Niveau non renseigné'}</span>
                <span>Intérêts : {item.profile?.interests || '—'}</span>
                <span>Objectifs : {item.profile?.goals || '—'}</span>
                <span>Soumis : {formatDate(item.submitted_at)}</span>
              </div>
              {item.report && (
                <details className="admin-quiz-report">
                  <summary>
                    Rapport · {item.report.percentage}% · {item.report.level}
                  </summary>
                  <p>{item.report.recommendation}</p>
                  <div className="admin-quiz-report-categories">
                    {item.report.category_scores.map(category => (
                      <span key={category.category}>
                        {category.category}: {category.earned_points}/{category.total_points}
                        {' '}({category.percentage}%)
                      </span>
                    ))}
                  </div>
                  <ol>
                    {item.report.question_results.map((answer, index) => (
                      <li key={`${answer.category}-${index}`}>
                        <strong>{answer.question}</strong>
                        <span>
                          {answer.correct ? 'Correct' : `Réponse donnée : ${answer.selected_answer}`}
                          {!answer.correct ? ` · Attendu : ${answer.correct_answer}` : ''}
                        </span>
                        <small>{answer.explanation}</small>
                      </li>
                    ))}
                  </ol>
                </details>
              )}
              <div className="admin-quiz-equivalences">
                <strong>Demandes d’équivalence</strong>
                {item.equivalence_requests?.length ? (
                  item.equivalence_requests.map(request => (
                    <span key={request.id}>
                      {request.program?.name || 'Formation'} · {request.status_label || request.status}
                      {request.origin_program ? ` · Origine : ${request.origin_program}` : ''}
                    </span>
                  ))
                ) : (
                  <span>Aucune demande associée.</span>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
