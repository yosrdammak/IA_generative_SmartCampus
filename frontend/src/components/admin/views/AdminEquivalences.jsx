import { useCallback, useEffect, useState } from 'react'
import { api } from '../../../api'
import EquivalenceAnalysis, { StatusPill } from '../../equivalence/EquivalenceAnalysis'
import { DECISION_TONE, REQUEST_STATUS_TONE, formatDate } from '../../equivalence/equivalenceMeta'
import '../../equivalence/equivalence.css'

const STATUS_FILTERS = [
  { value: '', label: 'Tous' },
  { value: 'soumis', label: 'À examiner' },
  { value: 'en_revue', label: 'En cours' },
  { value: 'decide', label: 'Décidés' },
]
const DECISIONS = [
  { value: 'favorable', label: 'Avis favorable' },
  { value: 'favorable_partiel', label: 'Avis favorable partiel' },
  { value: 'defavorable', label: 'Avis défavorable' },
]

function RequestTable({ addToast, onOpen }) {
  const [status, setStatus] = useState('soumis')
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    api.adminEquivalences(status)
      .then(list => { if (active) setItems(list) })
      .catch(err => addToast?.(err.message, 'error'))
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [status, addToast])

  return (
    <div className="eq-page">
      <div className="eq-chips" role="tablist" aria-label="Filtrer par statut">
        {STATUS_FILTERS.map(filter => (
          <button
            key={filter.value}
            role="tab"
            aria-selected={status === filter.value}
            className={`eq-chip ${status === filter.value ? 'active' : ''}`}
            onClick={() => { if (filter.value !== status) { setLoading(true); setStatus(filter.value) } }}
          >
            {filter.label}
          </button>
        ))}
      </div>
      {loading ? (
        <div className="loading" role="status"><span />Chargement des dossiers…</div>
      ) : items.length === 0 ? (
        <div className="eq-card eq-muted">Aucun dossier dans cette catégorie.</div>
      ) : (
        <div className="eq-table-wrap">
          <table className="eq-table">
            <thead>
              <tr>
                <th>N°</th><th>Candidat</th><th>Formation visée</th><th>Origine</th>
                <th>Pré-analyse</th><th>Statut</th><th>Soumis le</th>
              </tr>
            </thead>
            <tbody>
              {items.map(item => (
                <tr key={item.id}>
                  <td><button className="eq-link" style={{ marginTop: 0 }} onClick={() => onOpen(item.id)}>#{item.id}</button></td>
                  <td>
                    <strong>{item.candidate?.full_name}</strong>
                    <span className="eq-muted eq-small">{item.candidate?.email}</span>
                  </td>
                  <td>{item.program ? `${item.program.institution} · ${item.program.name}` : '—'}</td>
                  <td>{item.origin_program}<span className="eq-muted eq-small">{item.origin_institution}</span></td>
                  <td>{item.recognition_rate === null || item.recognition_rate === undefined ? '—' : `${Math.round(item.recognition_rate * 100)} %`}</td>
                  <td>
                    {item.decision
                      ? <StatusPill tone={DECISION_TONE[item.decision]}>{item.decision_label}</StatusPill>
                      : <StatusPill tone={REQUEST_STATUS_TONE[item.status]}>{item.status_label}</StatusPill>}
                  </td>
                  <td>{formatDate(item.submitted_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

function DecisionForm({ request, onDecided, addToast }) {
  const suggested = request.analysis?.reviewed_summary?.proposed_year
  const [form, setForm] = useState({
    decision: '',
    admitted_level: suggested ? (suggested === 1 ? '1re année' : `${suggested}e année`) : request.requested_level || '',
    comment: '',
  })
  const [saving, setSaving] = useState(false)

  async function submit(event) {
    event.preventDefault()
    if (!window.confirm('La décision sera communiquée au candidat et ne pourra plus être modifiée. Confirmer ?')) return
    setSaving(true)
    try {
      onDecided(await api.decideEquivalence(request.id, form))
      addToast?.('Décision enregistrée.', 'success')
    } catch (err) {
      addToast?.(err.message, 'error')
    } finally {
      setSaving(false)
    }
  }

  const unfavourable = form.decision === 'defavorable'
  return (
    <form className="eq-card eq-decision" onSubmit={submit}>
      <p className="eyebrow">DÉCISION DE LA COMMISSION</p>
      <h3>Statuer sur le dossier</h3>
      <p className="eq-muted eq-small" style={{ marginBottom: 14 }}>
        La pré-analyse est un outil d'aide : vérifiez le relevé de notes et ajustez les avis matière par matière avant de décider.
      </p>
      <div className="eq-grid">
        <label className="eq-field">
          Décision
          <select required value={form.decision} onChange={e => setForm({ ...form, decision: e.target.value })}>
            <option value="">Choisir…</option>
            {DECISIONS.map(d => <option key={d.value} value={d.value}>{d.label}</option>)}
          </select>
        </label>
        <label className="eq-field">
          Niveau d'admission accordé
          <input
            value={unfavourable ? '' : form.admitted_level}
            onChange={e => setForm({ ...form, admitted_level: e.target.value })}
            required={!unfavourable}
            disabled={unfavourable}
            maxLength={80}
            placeholder="ex. 2e année"
          />
          {suggested && <span className="eq-hint">Proposition de la pré-analyse : {suggested === 1 ? '1re' : `${suggested}e`} année</span>}
        </label>
      </div>
      <label className="eq-field" style={{ marginTop: 14 }}>
        Motivation {form.decision && form.decision !== 'favorable' ? '(obligatoire)' : '(facultatif)'}
        <textarea
          value={form.comment}
          onChange={e => setForm({ ...form, comment: e.target.value })}
          maxLength={3000}
          required={Boolean(form.decision) && form.decision !== 'favorable'}
          minLength={form.decision && form.decision !== 'favorable' ? 5 : undefined}
          placeholder="Matières à rattraper, conditions, justification…"
        />
      </label>
      <div className="eq-row" style={{ marginTop: 14 }}>
        <span className="eq-spacer" />
        <button className="button primary" disabled={saving}>{saving ? 'Enregistrement…' : 'Enregistrer la décision'}</button>
      </div>
    </form>
  )
}

function RequestReview({ requestId, onBack, addToast }) {
  const [request, setRequest] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api.adminEquivalence(requestId).then(setRequest).catch(err => addToast?.(err.message, 'error'))
  }, [requestId, addToast])

  const review = useCallback(async (match, payload) => {
    try {
      setRequest(await api.reviewEquivalenceMatch(requestId, match.id, payload))
      addToast?.('Avis enregistré.', 'success')
    } catch (err) {
      addToast?.(err.message, 'error')
    }
  }, [requestId, addToast])

  async function reanalyze() {
    if (!window.confirm('Relancer la comparaison ? Les avis déjà saisis matière par matière seront réinitialisés.')) return
    setBusy(true)
    try {
      setRequest(await api.reanalyzeEquivalence(requestId))
      addToast?.('Pré-analyse recalculée.', 'success')
    } catch (err) {
      addToast?.(err.message, 'error')
    } finally {
      setBusy(false)
    }
  }

  const download = fn => fn().catch(err => addToast?.(err.message, 'error'))

  if (!request) return <div className="loading" role="status"><span />Chargement du dossier…</div>
  const decided = request.status === 'decide'

  return (
    <div className="eq-page">
      <button type="button" className="eq-back" onClick={onBack}>← Tous les dossiers</button>
      <div className="eq-card">
        <div className="eq-row" style={{ alignItems: 'flex-start' }}>
          <div>
            <p className="eyebrow">DOSSIER N°{request.id}</p>
            <h3>{request.candidate?.full_name} → {request.program?.institution} · {request.program?.name}</h3>
            <span className="eq-muted eq-small">{request.candidate?.email} · soumis le {formatDate(request.submitted_at)}</span>
          </div>
          <span className="eq-spacer" />
          <StatusPill tone={REQUEST_STATUS_TONE[request.status]}>{request.status_label}</StatusPill>
        </div>
        <dl className="eq-dl" style={{ marginTop: 16 }}>
          <dt>Origine</dt><dd>{request.origin_program} — {request.origin_institution} ({request.origin_country || '—'})</dd>
          <dt>Niveau validé</dt><dd>{request.origin_level || '—'}</dd>
          <dt>Niveau demandé</dt><dd>{request.requested_level || '—'}</dd>
          {request.motivation && <><dt>Motivation</dt><dd>{request.motivation}</dd></>}
          <dt>Relevé de notes</dt>
          <dd>
            {request.transcript
              ? <button className="eq-link" style={{ marginTop: 0 }} onClick={() => download(() => api.downloadAdminEquivalenceTranscript(request.id, request.transcript.filename))}>{request.transcript.filename}</button>
              : <span className="eq-muted">Non fourni</span>}
          </dd>
        </dl>
        <div className="eq-row" style={{ marginTop: 16 }}>
          <button className="button ghost" onClick={() => download(() => api.downloadAdminEquivalenceReport(request.id))}>Rapport PDF</button>
          {!decided && <button className="button ghost" onClick={reanalyze} disabled={busy}>{busy ? 'Calcul…' : 'Relancer la pré-analyse'}</button>}
        </div>
      </div>

      <details className="eq-card">
        <summary style={{ cursor: 'pointer', fontWeight: 600 }}>Matières déclarées par le candidat ({request.subjects.length})</summary>
        <div className="eq-table-wrap" style={{ marginTop: 12 }}>
          <table className="eq-table">
            <thead><tr><th>Matière</th><th>Année</th><th>Heures</th><th>Crédits</th><th>Note</th><th>Contenu</th></tr></thead>
            <tbody>
              {request.subjects.map(s => (
                <tr key={s.id}>
                  <td><strong>{s.name}</strong></td><td>{s.year_label || '—'}</td><td>{s.hours ?? '—'}</td>
                  <td>{s.credits ?? '—'}</td><td>{s.grade ?? '—'}</td><td className="eq-muted">{s.description || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>

      {request.analysis && (
        <section className="eq-card">
          <p className="eyebrow">REVUE MATIÈRE PAR MATIÈRE</p>
          <EquivalenceAnalysis analysis={request.analysis} onReview={decided ? undefined : review} />
        </section>
      )}

      {decided ? (
        <section className={`eq-card eq-decision eq-decision--${DECISION_TONE[request.decision.value]}`}>
          <p className="eyebrow">DÉCISION RENDUE</p>
          <h3>{request.decision.label}</h3>
          <dl className="eq-dl" style={{ marginTop: 12 }}>
            {request.decision.admitted_level && <><dt>Niveau accordé</dt><dd>{request.decision.admitted_level}</dd></>}
            {request.decision.comment && <><dt>Motivation</dt><dd>{request.decision.comment}</dd></>}
            <dt>Par</dt><dd>{request.decision.decided_by || '—'}</dd>
            <dt>Date</dt><dd>{formatDate(request.decision.decided_at)}</dd>
          </dl>
        </section>
      ) : (
        <DecisionForm request={request} onDecided={setRequest} addToast={addToast} />
      )}
    </div>
  )
}

const EMPTY_SUBJECT = { name: '', semester: 1, credits: '', hours: '', keywords: '' }

function CurriculumManager({ addToast }) {
  const [programs, setPrograms] = useState([])
  const [programId, setProgramId] = useState('')
  const [subjects, setSubjects] = useState([])
  const [draft, setDraft] = useState(EMPTY_SUBJECT)
  const [editing, setEditing] = useState(null)

  useEffect(() => {
    api.adminPrograms()
      .then(list => {
        setPrograms(list)
        if (list.length) setProgramId(String(list[0].id))
      })
      .catch(err => addToast?.(err.message, 'error'))
  }, [addToast])

  useEffect(() => {
    if (!programId) return
    api.curriculum(programId).then(setSubjects).catch(err => addToast?.(err.message, 'error'))
  }, [programId, addToast])

  const payload = value => ({
    name: value.name,
    semester: Number(value.semester) || 1,
    credits: value.credits === '' ? null : Number(value.credits),
    hours: value.hours === '' ? null : Number(value.hours),
    keywords: String(value.keywords).split(',').map(k => k.trim()).filter(Boolean),
  })

  async function save(event) {
    event.preventDefault()
    try {
      if (editing) {
        const updated = await api.updateCurriculumSubject(editing, payload(draft))
        setSubjects(subjects.map(s => (s.id === editing ? updated : s)).sort((a, b) => a.semester - b.semester))
      } else {
        const created = await api.createCurriculumSubject(programId, payload(draft))
        setSubjects([...subjects, created].sort((a, b) => a.semester - b.semester))
      }
      setDraft(EMPTY_SUBJECT)
      setEditing(null)
      addToast?.('Référentiel mis à jour.', 'success')
    } catch (err) {
      addToast?.(err.message, 'error')
    }
  }

  async function remove(subject) {
    if (!window.confirm(`Retirer « ${subject.name} » du référentiel ?`)) return
    try {
      await api.deleteCurriculumSubject(subject.id)
      setSubjects(subjects.filter(s => s.id !== subject.id))
    } catch (err) {
      addToast?.(err.message, 'error')
    }
  }

  const edit = subject => {
    setEditing(subject.id)
    setDraft({
      name: subject.name,
      semester: subject.semester,
      credits: subject.credits ?? '',
      hours: subject.hours ?? '',
      keywords: subject.keywords.join(', '),
    })
  }

  return (
    <div className="eq-page">
      <div className="eq-card">
        <p className="eq-muted eq-small" style={{ marginBottom: 12 }}>
          Le référentiel est la base de comparaison de la pré-analyse : une matière par ligne, avec son semestre,
          ses crédits, son volume horaire et des mots-clés de contenu (séparés par des virgules).
        </p>
        <label className="eq-field" style={{ maxWidth: 480 }}>
          Formation
          <select value={programId} onChange={e => { setProgramId(e.target.value); setEditing(null); setDraft(EMPTY_SUBJECT) }}>
            {programs.map(p => <option key={p.id} value={p.id}>{p.institution} · {p.name}{p.published ? '' : ' (non publiée)'}</option>)}
          </select>
        </label>
      </div>

      <form className="eq-card eq-inline-form" onSubmit={save}>
        <input required minLength={2} maxLength={200} value={draft.name} onChange={e => setDraft({ ...draft, name: e.target.value })} placeholder="Intitulé de la matière" aria-label="Intitulé" />
        <input type="number" min="1" max="12" value={draft.semester} onChange={e => setDraft({ ...draft, semester: e.target.value })} aria-label="Semestre" title="Semestre" />
        <input type="number" min="0" max="60" step="0.5" value={draft.credits} onChange={e => setDraft({ ...draft, credits: e.target.value })} placeholder="Crédits" aria-label="Crédits" />
        <input type="number" min="0" max="1000" step="0.5" value={draft.hours} onChange={e => setDraft({ ...draft, hours: e.target.value })} placeholder="Heures" aria-label="Heures" />
        <input value={draft.keywords} onChange={e => setDraft({ ...draft, keywords: e.target.value })} placeholder="Mots-clés : sql, normalisation…" aria-label="Mots-clés" />
        <div className="eq-row">
          <button className="button primary eq-small-button" disabled={!programId}>{editing ? 'Mettre à jour' : 'Ajouter'}</button>
          {editing && <button type="button" className="button ghost eq-small-button" onClick={() => { setEditing(null); setDraft(EMPTY_SUBJECT) }}>Annuler</button>}
        </div>
      </form>

      {subjects.length === 0 ? (
        <div className="eq-card eq-muted">Aucune matière : les candidats ne peuvent pas encore demander d'équivalence pour cette formation.</div>
      ) : (
        <div className="eq-table-wrap">
          <table className="eq-table">
            <thead><tr><th>Sem.</th><th>Matière</th><th>Crédits</th><th>Heures</th><th>Mots-clés</th><th /></tr></thead>
            <tbody>
              {subjects.map(s => (
                <tr key={s.id}>
                  <td>S{s.semester}</td>
                  <td><strong>{s.name}</strong></td>
                  <td>{s.credits ?? '—'}</td>
                  <td>{s.hours ?? '—'}</td>
                  <td className="eq-muted">{s.keywords.join(', ') || '—'}</td>
                  <td>
                    <div className="eq-row" style={{ flexWrap: 'nowrap' }}>
                      <button className="eq-icon-button" onClick={() => edit(s)} aria-label={`Modifier ${s.name}`} title="Modifier">✎</button>
                      <button className="eq-icon-button" onClick={() => remove(s)} aria-label={`Supprimer ${s.name}`} title="Supprimer">✕</button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

export default function AdminEquivalences({ addToast }) {
  const [tab, setTab] = useState('requests')
  const [openId, setOpenId] = useState(null)

  return (
    <div className="admin-view-enter eq-page">
      <div className="eq-tabs" role="tablist">
        <button role="tab" aria-selected={tab === 'requests'} className={`eq-tab ${tab === 'requests' ? 'active' : ''}`} onClick={() => { setTab('requests'); setOpenId(null) }}>
          Dossiers d'équivalence
        </button>
        <button role="tab" aria-selected={tab === 'curriculum'} className={`eq-tab ${tab === 'curriculum' ? 'active' : ''}`} onClick={() => setTab('curriculum')}>
          Référentiels des formations
        </button>
      </div>
      {tab === 'curriculum' ? (
        <CurriculumManager addToast={addToast} />
      ) : openId ? (
        <RequestReview requestId={openId} onBack={() => setOpenId(null)} addToast={addToast} />
      ) : (
        <RequestTable addToast={addToast} onOpen={setOpenId} />
      )}
    </div>
  )
}
