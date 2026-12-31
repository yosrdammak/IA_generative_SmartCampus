import { useEffect, useState } from 'react'
import { api } from '../../api'
import './personalizedQuiz.css'

export default function PersonalizedQuiz({
  initialOrientation = '',
  conversationContext = [],
  embedded = false,
}) {
  const [profile, setProfile] = useState(null)
  const [filieres, setFilieres] = useState([])
  const [history, setHistory] = useState([])
  const [orientation, setOrientation] = useState('')
  const [filiereId, setFiliereId] = useState('')
  const [quiz, setQuiz] = useState(null)
  const [answers, setAnswers] = useState([])
  const [currentQuestion, setCurrentQuestion] = useState(0)
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    Promise.all([api.profile(), api.programCatalogue(), api.myQuizzes()])
      .then(([candidateProfile, catalogue, attempts]) => {
        if (!active) return
        setProfile(candidateProfile)
        setOrientation(
          initialOrientation
          || candidateProfile.interests
          || candidateProfile.goals
          || ''
        )
        setFilieres(Array.isArray(catalogue) ? catalogue : [])
        setHistory(Array.isArray(attempts) ? attempts : [])
      })
      .catch(err => {
        if (active) setError(err.message || 'Impossible de charger votre profil.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => { active = false }
  }, [initialOrientation])

  async function start(event) {
    event.preventDefault()
    setError('')
    setResult(null)
    setLoading(true)
    setGenerating(true)
    try {
      const created = await api.startPersonalizedQuiz(
        orientation.trim(),
        filiereId,
        conversationContext
      )
      setQuiz(created)
      setAnswers(Array(created.questions.length).fill(null))
      setCurrentQuestion(0)
    } catch (err) {
      setError(err.message || 'Impossible de créer le QCM.')
    } finally {
      setLoading(false)
      setGenerating(false)
    }
  }

  async function submit(event) {
    event.preventDefault()
    if (!quiz || answers.some(answer => answer === null)) return
    setError('')
    setSubmitting(true)
    try {
      const submitted = await api.submitQuiz(quiz.id, answers)
      setResult(submitted)
      setHistory(current => [submitted, ...current])
      setQuiz(null)
    } catch (err) {
      setError(err.message || 'Impossible de transmettre le score.')
    } finally {
      setSubmitting(false)
    }
  }

  function continueInterview(event) {
    event.preventDefault()
    if (answers[currentQuestion] === null) return
    setCurrentQuestion(index => index + 1)
  }

  const question = quiz?.questions[currentQuestion]
  const report = result?.report

  return (
    <div className={`personalized-quiz${embedded ? ' personalized-quiz--embedded' : ''}`}>
      {embedded ? (
        <div className="quiz-embedded-header">
          <div>
            <p className="eyebrow">ÉVALUATION INDICATIVE</p>
            <h3>QCM personnalisé par l&apos;agent IA</h3>
          </div>
          <span>Questions techniques selon la formation choisie et votre niveau (bac, prépa, licence ou master).</span>
        </div>
      ) : (
        <header className="page-intro split">
          <div>
            <p className="eyebrow">TEST TECHNIQUE PERSONNALISÉ</p>
            <h2>Un QCM pour tester<br /><em>votre orientation.</em></h2>
            <p>Des questions techniques selon la formation choisie et votre niveau (bac, prépa, licence ou master). Le score est transmis à l’administration avec votre profil.</p>
          </div>
          <div className="quiz-disclaimer">
            <strong>Évaluation indicative</strong>
            <span>Ce QCM ne constitue ni une décision d’admission ni une demande d’équivalence.</span>
          </div>
        </header>
      )}

      {loading && (
        <div className="loading" role="status">
          <span />
          {generating
            ? 'L’agent prépare votre QCM technique…'
            : 'Chargement…'}
        </div>
      )}
      {error && <p className="form-error" role="alert">{error}</p>}

      {!loading && !quiz && (
        <form className="panel quiz-form" onSubmit={start}>
          <div>
            <label htmlFor="quiz-orientation">Domaine ou orientation</label>
            <input
              id="quiz-orientation"
              maxLength={150}
              value={orientation}
              onChange={event => setOrientation(event.target.value)}
              placeholder="Ex. Génie logiciel, finance, génie civil…"
            />
            <small>Vous pouvez reprendre ici une orientation recommandée par l’assistant.</small>
          </div>
          <div>
            <label htmlFor="quiz-filiere">Filière / établissement (facultatif)</label>
            <select
              id="quiz-filiere"
              value={filiereId}
              onChange={event => setFiliereId(event.target.value)}
            >
              <option value="">Aucun rattachement</option>
              {filieres.map(filiere => (
                <option key={filiere.id} value={filiere.id}>
                  {filiere.label} · {filiere.etablissement}
                </option>
              ))}
            </select>
            <small>Ce choix détermine les sujets du QCM et l’établissement qui reçoit le résultat.</small>
          </div>
          <div className="quiz-profile-hint">
            Profil utilisé : {profile?.academic_level || 'niveau non renseigné (questions de niveau bac)'}
            {profile?.interests ? ` · ${profile.interests}` : ''}
            {conversationContext.length > 0
              ? ` · ${conversationContext.length} de vos messages récents seront aussi pris en compte`
              : ''}
          </div>
          <button className="button primary" type="submit" disabled={!orientation.trim()}>
            Créer mon QCM
          </button>
        </form>
      )}

      {quiz && (
        <form
          className="panel quiz-form"
          onSubmit={currentQuestion === quiz.questions.length - 1 ? submit : continueInterview}
        >
          <div className="quiz-form-heading">
            <div>
              <p className="eyebrow">{quiz.orientation}</p>
              <h3>Entretien technique · Question {currentQuestion + 1} / {quiz.total}</h3>
            </div>
          </div>
          <div
            className="quiz-progress"
            role="progressbar"
            aria-label="Progression de l’entretien"
            aria-valuemin={1}
            aria-valuemax={quiz.total}
            aria-valuenow={currentQuestion + 1}
          >
            <span style={{ width: `${((currentQuestion + 1) / quiz.total) * 100}%` }} />
          </div>
          {question && (
            <fieldset className="quiz-question" key={currentQuestion}>
              <legend>{question.question}</legend>
              <small>{question.category} · {question.difficulty} · {question.points} pt</small>
              {question.options.map((option, optionIndex) => (
                <label key={optionIndex}>
                  <input
                    type="radio"
                    name={`question-${currentQuestion}`}
                    value={optionIndex}
                    checked={answers[currentQuestion] === optionIndex}
                    onChange={() => setAnswers(current => current.map(
                      (answer, index) => index === currentQuestion ? optionIndex : answer
                    ))}
                  />
                  <span>{option}</span>
                </label>
              ))}
            </fieldset>
          )}
          <div className="quiz-interview-actions">
            <button
              className="button ghost"
              type="button"
              onClick={() => setCurrentQuestion(index => Math.max(0, index - 1))}
              disabled={currentQuestion === 0 || submitting}
            >
              Question précédente
            </button>
            <button
              className="button primary"
              type="submit"
              disabled={answers[currentQuestion] === null || submitting}
            >
              {submitting
                ? 'Génération du rapport…'
                : currentQuestion === quiz.total - 1
                  ? 'Terminer et voir mon rapport'
                  : 'Question suivante'}
            </button>
          </div>
        </form>
      )}

      {result && (
        <section className="panel quiz-result" role="status">
          <p className="eyebrow">RAPPORT D’ÉVALUATION · TRANSMIS À L’ADMINISTRATION</p>
          <h3>{result.orientation}</h3>
          <strong>{report?.percentage ?? 0}% · {report?.level || 'Résultat'}</strong>
          <span>Score : {result.score} / {result.total}</span>
          <p>{report?.recommendation}</p>
          <div className="quiz-report-categories">
            {report?.category_scores?.map(item => (
              <div className="quiz-report-category" key={item.category}>
                <span>{item.category}</span>
                <strong>{item.earned_points} / {item.total_points} · {item.percentage}%</strong>
              </div>
            ))}
          </div>
          <h4>Détail des réponses</h4>
          <ol className="quiz-report-questions">
            {report?.question_results?.map((item, index) => (
              <li key={`${item.category}-${index}`}>
                <strong>{item.question}</strong>
                <span className={item.correct ? 'quiz-answer-correct' : 'quiz-answer-incorrect'}>
                  {item.correct ? 'Bonne réponse' : `Ta réponse : ${item.selected_answer}`}
                </span>
                {!item.correct && <span>Réponse attendue : {item.correct_answer}</span>}
                <small>{item.explanation}</small>
              </li>
            ))}
          </ol>
          <small className="quiz-report-criteria">{report?.criteria}</small>
        </section>
      )}

      {!loading && history.length > 0 && (
        <section className="panel quiz-history">
          <h3>Mes résultats précédents</h3>
          {history.map((attempt, index) => (
            <div className="quiz-history-row" key={`${attempt.id}-${index}`}>
              <span>{attempt.orientation}</span>
              <strong>{attempt.report?.percentage != null ? `${attempt.report.percentage}%` : attempt.score === null ? 'En attente' : `${attempt.score} / ${attempt.total}`}</strong>
              <small>{attempt.submitted_at ? new Date(attempt.submitted_at).toLocaleString('fr-FR') : 'Non soumis'}</small>
            </div>
          ))}
        </section>
      )}
    </div>
  )
}
