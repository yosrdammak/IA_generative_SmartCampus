import { useEffect, useMemo, useState } from 'react'
import { api } from '../../api'
import EquivalenceAnalysis, { StatusPill } from '../equivalence/EquivalenceAnalysis'
import { DECISION_TONE, REQUEST_STATUS_TONE, formatDate } from '../equivalence/equivalenceMeta'
import '../equivalence/equivalence.css'

const EMPTY_SUBJECT = { name: '', year_label: '', hours: '', credits: '', grade: '', description: '' }
const EMPTY_FORM = {
  program_id: '',
  origin_institution: '',
  origin_program: '',
  origin_country: 'Tunisie',
  origin_level: '',
  requested_level: '',
  motivation: '',
  consent: false,
  subjects: [{ ...EMPTY_SUBJECT }],
}

const toNumber = value => (value === '' || value === null || value === undefined ? null : Number(value))
const toText = value => (value === null || value === undefined ? '' : String(value))

function formFromRequest(req) {
  return {
    program_id: req.program?.id ? String(req.program.id) : '',
    origin_institution: req.origin_institution,
    origin_program: req.origin_program,
    origin_country: req.origin_country,
    origin_level: req.origin_level,
    requested_level: req.requested_level,
    motivation: req.motivation,
    consent: req.consent,
    subjects: req.subjects.length
      ? req.subjects.map(s => ({
        name: s.name,
        year_label: s.year_label,
        hours: toText(s.hours),
        credits: toText(s.credits),
        grade: toText(s.grade),
        description: s.description,
      }))
      : [{ ...EMPTY_SUBJECT }],
  }
}

function payloadFromForm(form) {
  return {
    program_id: Number(form.program_id),
    origin_institution: form.origin_institution,
    origin_program: form.origin_program,
    origin_country: form.origin_country,
    origin_level: form.origin_level,
    requested_level: form.requested_level,
    motivation: form.motivation,
    consent: form.consent,
    subjects: form.subjects
      .filter(s => Object.values(s).some(v => String(v).trim() !== ''))
      .map(s => ({
        name: s.name,
        year_label: s.year_label,
        hours: toNumber(s.hours),
        credits: toNumber(s.credits),
        grade: toNumber(s.grade),
        description: s.description,
      })),
  }
}

function RequestList({ items, onOpen, onCreate }) {
  return (
    <div className="eq-page">
      <div className="page-intro split">
        <div>
          <p className="eyebrow">ÉQUIVALENCES ACADÉMIQUES</p>
          <h2>Faites reconnaître<br /><em>votre parcours.</em></h2>
          <p>Vous avez déjà suivi des études supérieures ? Décrivez vos matières : SmartCampus les compare au programme de la formation visée et prépare votre dossier pour la commission.</p>
        </div>
        <button className="button primary" onClick={onCreate}>Nouvelle demande →</button>
      </div>
      {items.length === 0 ? (
        <div className="eq-card eq-muted">Aucune demande pour le moment. Commencez par « Nouvelle demande ».</div>
      ) : (
        <div className="eq-list">
          {items.map(item => (
            <button key={item.id} className="eq-list-item" onClick={() => onOpen(item.id)}>
              <div>
                <strong>{item.program ? `${item.program.institution} · ${item.program.name}` : 'Formation'}</strong>
                <div className="eq-list-meta">
                  <span>Dossier n°{item.id}</span>
                  <span>{item.origin_program} — {item.origin_institution}</span>
                  <span>{item.subject_count} matière{item.subject_count > 1 ? 's' : ''}</span>
                  {item.recognition_rate !== null && item.recognition_rate !== undefined && (
                    <span>Pré-analyse : {Math.round(item.recognition_rate * 100)} % reconnus</span>
                  )}
                </div>
              </div>
              <div className="eq-row">
                {item.decision && <StatusPill tone={DECISION_TONE[item.decision]}>{item.decision_label}</StatusPill>}
                <StatusPill tone={REQUEST_STATUS_TONE[item.status]}>{item.status_label}</StatusPill>
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

function SubjectRows({ subjects, onChange, disabled }) {
  const [openDesc, setOpenDesc] = useState(() => new Set())
  const update = (index, key, value) => onChange(subjects.map((s, i) => (i === index ? { ...s, [key]: value } : s)))
  const remove = index => onChange(subjects.length > 1 ? subjects.filter((_, i) => i !== index) : [{ ...EMPTY_SUBJECT }])
  const toggleDesc = index => setOpenDesc(prev => {
    const next = new Set(prev)
    if (next.has(index)) next.delete(index)
    else next.add(index)
    return next
  })

  return (
    <div className="eq-subjects">
      <div className="eq-subject eq-subjects-head" aria-hidden="true">
        <span>Intitulé</span><span>Année / semestre</span><span>Heures</span><span>Crédits</span><span>Note /20</span><span /><span />
      </div>
      {subjects.map((subject, index) => (
        <div key={index} className="eq-subject">
          <input
            value={subject.name}
            onChange={e => update(index, 'name', e.target.value)}
            placeholder="ex. Algorithmique 1"
            aria-label={`Intitulé de la matière ${index + 1}`}
            maxLength={200}
            disabled={disabled}
          />
          <input value={subject.year_label} onChange={e => update(index, 'year_label', e.target.value)} placeholder="L1 - S1" aria-label="Année ou semestre" maxLength={40} disabled={disabled} />
          <input type="number" min="0" max="1000" step="0.5" value={subject.hours} onChange={e => update(index, 'hours', e.target.value)} placeholder="42" aria-label="Volume horaire" disabled={disabled} />
          <input type="number" min="0" max="60" step="0.5" value={subject.credits} onChange={e => update(index, 'credits', e.target.value)} placeholder="5" aria-label="Crédits" disabled={disabled} />
          <input type="number" min="0" max="20" step="0.01" value={subject.grade} onChange={e => update(index, 'grade', e.target.value)} placeholder="12.5" aria-label="Note sur 20" disabled={disabled} />
          <button
            type="button"
            className={`eq-icon-button ${openDesc.has(index) || subject.description ? 'active' : ''}`}
            onClick={() => toggleDesc(index)}
            title="Contenu de la matière"
            aria-label="Afficher le contenu de la matière"
          >≡</button>
          <button type="button" className="eq-icon-button" onClick={() => remove(index)} title="Retirer" aria-label={`Retirer la matière ${index + 1}`} disabled={disabled}>✕</button>
          {(openDesc.has(index) || subject.description) && (
            <input
              className="eq-subject-desc"
              value={subject.description}
              onChange={e => update(index, 'description', e.target.value)}
              placeholder="Contenu / chapitres (ex. tri, complexité, récursivité) — améliore la précision de la comparaison"
              maxLength={2000}
              aria-label="Contenu de la matière"
              disabled={disabled}
            />
          )}
        </div>
      ))}
      <div>
        <button type="button" className="button ghost" onClick={() => onChange([...subjects, { ...EMPTY_SUBJECT }])} disabled={disabled}>
          + Ajouter une matière
        </button>
      </div>
    </div>
  )
}

function Editor({ request, programs, onSaved, onBack }) {
  const [form, setForm] = useState(() => (request ? formFromRequest(request) : EMPTY_FORM))
  const [current, setCurrent] = useState(request)
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState(null)
  const [showCurriculum, setShowCurriculum] = useState(false)
  const program = programs.find(p => String(p.id) === String(form.program_id))
  const curriculumMissing = Boolean(program) && !program.curriculum_available
  const set = (key, value) => setForm(prev => ({ ...prev, [key]: value }))

  async function save() {
    const payload = payloadFromForm(form)
    const saved = current ? await api.updateEquivalence(current.id, payload) : await api.createEquivalence(payload)
    setCurrent(saved)
    onSaved(saved)
    return saved
  }

  async function run(kind, action) {
    setBusy(kind)
    setMessage(null)
    try {
      const result = await action()
      if (result) {
        setCurrent(result)
        onSaved(result)
      }
    } catch (err) {
      setMessage({ type: 'error', text: err.message })
    } finally {
      setBusy('')
    }
  }

  const handleSave = event => {
    event.preventDefault()
    run('save', async () => {
      const saved = await save()
      setMessage({ type: 'success', text: 'Brouillon enregistré.' })
      return saved
    })
  }
  const handleAnalyze = () => run('analyze', async () => {
    const saved = await save()
    return api.analyzeEquivalence(saved.id)
  })
  const handleSubmit = () => {
    if (!window.confirm('Une fois soumis, le dossier ne pourra plus être modifié. Confirmer le dépôt ?')) return
    run('submit', async () => {
      const saved = await save()
      const submitted = await api.submitEquivalence(saved.id)
      setMessage({ type: 'success', text: 'Dossier soumis : la commission pédagogique va l\'examiner.' })
      return submitted
    })
  }
  const handleTranscript = file => run('upload', async () => {
    const saved = current || await save()
    await api.uploadEquivalenceTranscript(saved.id, file)
    setMessage({ type: 'success', text: 'Relevé de notes déposé.' })
    return api.equivalence(saved.id)
  })

  const submitted = current && current.status !== 'brouillon'
  if (submitted) return <RequestDetail request={current} onBack={onBack} message={message} />

  return (
    <form className="eq-page eq-page--editor" onSubmit={handleSave}>
      <header className="eq-hero">
        <div className="eq-hero-top">
          <button type="button" className="eq-back" onClick={onBack}>
            <span aria-hidden="true">←</span> Mes demandes
          </button>
          <span className="eq-hero-status">{current ? `Dossier n°${current.id}` : 'Nouveau dossier'}</span>
        </div>
        <div className="eq-hero-body">
          <div className="eq-hero-copy">
            <p className="eyebrow">ÉQUIVALENCE ACADÉMIQUE</p>
            <h2>Votre demande d'équivalence</h2>
            <p>
              Renseignez la formation visée et les matières que vous avez suivies.
              La pré-analyse vous donnera un aperçu des correspondances avant l'examen de votre dossier.
            </p>
          </div>
          <ol className="eq-hero-steps" aria-label="Étapes de la demande">
            <li><span>01</span><div><strong>Formation visée</strong><small>Programme et niveau</small></div></li>
            <li><span>02</span><div><strong>Parcours d'origine</strong><small>Établissement fréquenté</small></div></li>
            <li><span>03</span><div><strong>Matières suivies</strong><small>Notes, crédits et contenu</small></div></li>
            <li><span>04</span><div><strong>Justificatifs</strong><small>Relevé et consentement</small></div></li>
          </ol>
        </div>
      </header>

      <section className="eq-card">
        <div className="eq-card-head">
          <span className="eq-step">01</span>
          <div><h3>Formation visée</h3><p>La pré-analyse compare vos matières au programme officiel de cette formation.</p></div>
        </div>
        <div className="eq-grid">
          <label className="eq-field">
            Formation
            <select required value={form.program_id} onChange={e => set('program_id', e.target.value)}>
              <option value="">Sélectionner une formation</option>
              {programs.map(p => (
                <option key={p.id} value={p.id}>
                  {p.institution} · {p.name}{p.curriculum_available ? '' : ' (programme bientôt disponible)'}
                </option>
              ))}
            </select>
          </label>
          <label className="eq-field">
            Niveau demandé
            <input value={form.requested_level} onChange={e => set('requested_level', e.target.value)} placeholder="ex. 2e année" maxLength={80} />
          </label>
        </div>
        {curriculumMissing && (
          <div className="eq-notice" style={{ marginTop: 12 }} role="status">
            Le référentiel des matières de cette formation n'a pas encore été défini par l'administration.
            Vous pouvez enregistrer votre brouillon, mais la pré-analyse et la soumission seront disponibles
            dès que l'administration aura ajouté les matières de cette formation.
          </div>
        )}
        {program?.curriculum_available && (
          <div style={{ marginTop: 12 }}>
            <button type="button" className="eq-link" onClick={() => setShowCurriculum(!showCurriculum)} aria-expanded={showCurriculum}>
              {showCurriculum ? 'Masquer' : 'Voir'} le programme de référence ({program.curriculum.length} matières)
            </button>
            {showCurriculum && (
              <ul className="eq-reasons">
                {program.curriculum.map(c => (
                  <li key={c.id}>S{c.semester} · {c.name}{c.credits ? ` · ${c.credits} cr.` : ''}{c.hours ? ` · ${c.hours} h` : ''}</li>
                ))}
              </ul>
            )}
          </div>
        )}
      </section>

      <section className="eq-card">
        <div className="eq-card-head">
          <span className="eq-step">02</span>
          <div><h3>Parcours d'origine</h3><p>Où avez-vous suivi les études dont vous demandez la reconnaissance ?</p></div>
        </div>
        <div className="eq-grid">
          <label className="eq-field">Établissement<input required minLength={2} maxLength={200} value={form.origin_institution} onChange={e => set('origin_institution', e.target.value)} placeholder="ex. Faculté des Sciences de Sfax" /></label>
          <label className="eq-field">Formation suivie<input required minLength={2} maxLength={200} value={form.origin_program} onChange={e => set('origin_program', e.target.value)} placeholder="ex. Licence en informatique" /></label>
          <label className="eq-field">Pays<input maxLength={80} value={form.origin_country} onChange={e => set('origin_country', e.target.value)} /></label>
          <label className="eq-field">Niveau validé<input maxLength={80} value={form.origin_level} onChange={e => set('origin_level', e.target.value)} placeholder="ex. L1 validée" /></label>
        </div>
      </section>

      <section className="eq-card">
        <div className="eq-card-head">
          <span className="eq-step">03</span>
          <div><h3>Matières suivies</h3><p>Une ligne par matière, telle qu'elle figure sur votre relevé de notes. Plus vous êtes précis (volume, note, contenu), plus la pré-analyse est fiable.</p></div>
        </div>
        <SubjectRows subjects={form.subjects} onChange={subjects => set('subjects', subjects)} />
      </section>

      <section className="eq-card">
        <div className="eq-card-head">
          <span className="eq-step">04</span>
          <div><h3>Justificatifs et consentement</h3><p>Le relevé de notes officiel permet à la commission de vérifier les informations saisies.</p></div>
        </div>
        <div className="eq-grid">
          <label className="eq-field">
            Relevé de notes (PDF, 5 Mo max.)
            <input type="file" accept="application/pdf" onChange={e => e.target.files[0] && handleTranscript(e.target.files[0])} disabled={busy !== ''} />
            {current?.transcript && <span className="eq-hint">Déposé : {current.transcript.filename}</span>}
          </label>
          <label className="eq-field">
            Motivation (facultatif)
            <textarea maxLength={3000} value={form.motivation} onChange={e => set('motivation', e.target.value)} placeholder="Contexte de votre demande, projet professionnel…" />
          </label>
        </div>
        <label className="eq-consent" style={{ marginTop: 14 }}>
          <input type="checkbox" checked={form.consent} onChange={e => set('consent', e.target.checked)} />
          <span>J'accepte que mes données académiques soient traitées pour l'étude de ma demande d'équivalence et je certifie l'exactitude des informations fournies.</span>
        </label>
      </section>

      {message && <div className={`eq-notice eq-notice--${message.type}`} role="status">{message.text}</div>}

      <div className="eq-row">
        <button type="submit" className="button ghost" disabled={busy !== ''}>{busy === 'save' ? 'Enregistrement…' : 'Enregistrer le brouillon'}</button>
        <button type="button" className="button ghost" onClick={handleAnalyze} disabled={busy !== '' || !form.program_id || curriculumMissing}>
          {busy === 'analyze' ? 'Analyse en cours…' : 'Lancer la pré-analyse'}
        </button>
        <span className="eq-spacer" />
        <button type="button" className="button primary" onClick={handleSubmit} disabled={busy !== '' || !form.consent || !form.program_id || curriculumMissing}>
          {busy === 'submit' ? 'Envoi…' : 'Soumettre le dossier →'}
        </button>
      </div>

      {current?.analysis && (
        <section className="eq-card">
          <div className="eq-card-head">
            <span className="eq-step">✦</span>
            <div><h3>Pré-analyse de vos équivalences</h3><p>Analyse du {formatDate(current.analysis.analyzed_at)}. Modifiez vos matières puis relancez l'analyse si besoin.</p></div>
          </div>
          <EquivalenceAnalysis analysis={current.analysis} />
        </section>
      )}
    </form>
  )
}

function RequestDetail({ request, onBack, message }) {
  const [error, setError] = useState('')
  const decision = request.decision
  const download = () => api.downloadEquivalenceReport(request.id).catch(err => setError(err.message))

  return (
    <div className="eq-page">
      <button type="button" className="eq-back" onClick={onBack}>← Mes demandes</button>
      <div className="page-intro split">
        <div>
          <p className="eyebrow">DOSSIER N°{request.id}</p>
          <h2>{request.program?.name}</h2>
          <p>{request.origin_program} — {request.origin_institution}</p>
        </div>
        <div className="eq-row">
          <StatusPill tone={REQUEST_STATUS_TONE[request.status]}>{request.status_label}</StatusPill>
          {request.analysis && <button className="button ghost" onClick={download}>Télécharger le rapport (PDF)</button>}
        </div>
      </div>
      {message && <div className={`eq-notice eq-notice--${message.type}`} role="status">{message.text}</div>}
      {error && <div className="eq-notice eq-notice--error">{error}</div>}

      {decision ? (
        <section className={`eq-card eq-decision eq-decision--${DECISION_TONE[decision.value]}`}>
          <p className="eyebrow">DÉCISION DE LA COMMISSION</p>
          <h3>{decision.label}</h3>
          <dl className="eq-dl" style={{ marginTop: 12 }}>
            {decision.admitted_level && <><dt>Niveau accordé</dt><dd>{decision.admitted_level}</dd></>}
            {decision.comment && <><dt>Motivation</dt><dd>{decision.comment}</dd></>}
            <dt>Date</dt><dd>{formatDate(decision.decided_at)}</dd>
          </dl>
        </section>
      ) : (
        <div className="eq-notice">
          Votre dossier a été transmis le {formatDate(request.submitted_at)}. La pré-analyse ci-dessous est indicative :
          la décision officielle sera prise par la commission pédagogique.
        </div>
      )}

      {request.analysis && (
        <section className="eq-card">
          <EquivalenceAnalysis analysis={request.analysis} />
        </section>
      )}
    </div>
  )
}

export default function Equivalence() {
  const [items, setItems] = useState([])
  const [programs, setPrograms] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState(null) // null = liste, 'new', ou un dossier

  useEffect(() => {
    Promise.all([api.equivalences(), api.equivalencePrograms()])
      .then(([list, progs]) => { setItems(list); setPrograms(progs) })
      .catch(err => setError(err.message))
      .finally(() => setLoading(false))
  }, [])

  const refreshList = () => api.equivalences().then(setItems).catch(() => {})
  const open = id => {
    setError('')
    api.equivalence(id).then(setSelected).catch(err => setError(err.message))
  }
  const back = () => { setSelected(null); refreshList() }
  const editorKey = useMemo(() => (selected && selected !== 'new' ? `req-${selected.id}` : 'new'), [selected])

  if (loading) return <div className="loading"><span />Chargement de vos demandes…</div>
  if (error && !selected) return <div className="eq-notice eq-notice--error">{error}</div>
  if (!selected) return <RequestList items={items} onOpen={open} onCreate={() => setSelected('new')} />
  if (selected !== 'new' && selected.status !== 'brouillon') return <RequestDetail request={selected} onBack={back} />
  return (
    <Editor
      key={editorKey}
      request={selected === 'new' ? null : selected}
      programs={programs}
      onSaved={refreshList}
      onBack={back}
    />
  )
}
