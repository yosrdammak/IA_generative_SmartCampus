import { useState } from 'react'
import { MATCH_STATUS } from './equivalenceMeta'
import './equivalence.css'

export function StatusPill({ tone = 'neutral', children }) {
  return <span className={`eq-pill eq-pill--${tone}`}>{children}</span>
}

const pct = value => (value === null || value === undefined ? '—' : `${Math.round(value * 100)} %`)
const num = (value, suffix = '') => (value === null || value === undefined ? '—' : `${value}${suffix}`)

function Summary({ summary, title }) {
  const { counts, totals, unit } = summary
  return (
    <div className="eq-summary">
      <div className="eq-summary-head">
        <p className="eyebrow">{title}</p>
        <strong className="eq-rate">{pct(summary.recognition_rate)}</strong>
        <span className="eq-muted">de {summary.total} {unit} reconnus comme équivalents</span>
      </div>
      <div className="eq-counts">
        {Object.entries(MATCH_STATUS).map(([key, meta]) => (
          <div key={key} className={`eq-count eq-count--${meta.tone}`}>
            <strong>{counts[key]}</strong>
            <span>{meta.label}{counts[key] > 1 ? 's' : ''}</span>
            <small>{totals[key]} {unit}</small>
          </div>
        ))}
      </div>
      {summary.by_year.length > 0 && (
        <div className="eq-years">
          {summary.by_year.map(year => (
            <div key={year.year} className="eq-year">
              <div className="eq-year-label">
                <span>{year.label}</span>
                <span className="eq-muted">{pct(year.rate)}</span>
              </div>
              <div className="eq-bar" role="img" aria-label={`${year.label} : ${pct(year.rate)} équivalent`}>
                <span className="eq-bar-ok" style={{ width: `${year.total ? (year.equivalent / year.total) * 100 : 0}%` }} />
                <span className="eq-bar-partial" style={{ width: `${year.total ? (year.partiel / year.total) * 100 : 0}%` }} />
              </div>
            </div>
          ))}
        </div>
      )}
      <p className="eq-proposal"><strong>Proposition indicative :</strong> {summary.proposal}</p>
      {summary.unmatched_sources.length > 0 && (
        <p className="eq-muted eq-small">
          Matières suivies sans correspondance : {summary.unmatched_sources.map(s => s.name).join(', ')}.
        </p>
      )}
    </div>
  )
}

function ReviewControls({ match, onReview, disabled }) {
  const [status, setStatus] = useState(match.overridden ? match.final_status : '')
  const [comment, setComment] = useState(match.reviewer_comment || '')
  const [saving, setSaving] = useState(false)
  const dirty = status !== (match.overridden ? match.final_status : '') || comment !== (match.reviewer_comment || '')

  async function save() {
    setSaving(true)
    try {
      await onReview(match, { final_status: status || null, reviewer_comment: comment })
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="eq-review">
      <select
        value={status}
        onChange={e => setStatus(e.target.value)}
        disabled={disabled}
        aria-label={`Avis retenu pour ${match.target.name}`}
      >
        <option value="">Reprendre la pré-analyse</option>
        {Object.entries(MATCH_STATUS).map(([key, meta]) => <option key={key} value={key}>{meta.label}</option>)}
      </select>
      <input
        value={comment}
        onChange={e => setComment(e.target.value)}
        placeholder="Commentaire (facultatif)"
        maxLength={1000}
        disabled={disabled}
        aria-label={`Commentaire pour ${match.target.name}`}
      />
      {dirty && !disabled && (
        <button type="button" className="button primary eq-small-button" onClick={save} disabled={saving}>
          {saving ? '…' : 'Enregistrer'}
        </button>
      )}
    </div>
  )
}

export default function EquivalenceAnalysis({ analysis, onReview, reviewDisabled = false }) {
  const [openRow, setOpenRow] = useState(null)
  if (!analysis) return null
  const reviewed = Boolean(analysis.reviewed_summary)
  const summary = reviewed ? analysis.reviewed_summary : analysis.summary

  return (
    <section className="eq-analysis">
      <Summary
        summary={summary}
        title={reviewed ? 'SYNTHÈSE APRÈS REVUE' : 'PRÉ-ANALYSE AUTOMATIQUE'}
      />
      <div className="eq-table-wrap">
        <table className="eq-table">
          <thead>
            <tr>
              <th>Matière du référentiel</th>
              <th>Matière(s) d'origine</th>
              <th>Note</th>
              <th>Similarité</th>
              <th>Volume</th>
              <th>Pré-analyse</th>
              {reviewed && <th>Avis retenu</th>}
            </tr>
          </thead>
          <tbody>
            {analysis.matches.map(match => {
              const auto = MATCH_STATUS[match.auto_status]
              const final = reviewed ? MATCH_STATUS[match.final_status] : null
              const open = openRow === match.id
              return (
                <tr key={match.id} className={match.overridden ? 'eq-row-overridden' : ''}>
                  <td>
                    <strong>{match.target.name}</strong>
                    <span className="eq-muted eq-small">
                      S{match.target.semester} · {num(match.target.credits, ' cr.')} · {num(match.target.hours, ' h')}
                    </span>
                  </td>
                  <td>{match.sources.length ? match.sources.map(s => s.name).join(', ') : <span className="eq-muted">—</span>}</td>
                  <td>{num(match.grade, '/20')}</td>
                  <td>{match.sources.length ? pct(match.similarity) : '—'}</td>
                  <td>{pct(match.coverage)}</td>
                  <td>
                    <StatusPill tone={auto.tone}>{auto.label}</StatusPill>
                    <button
                      type="button"
                      className="eq-link"
                      onClick={() => setOpenRow(open ? null : match.id)}
                      aria-expanded={open}
                    >
                      {open ? 'Masquer' : 'Pourquoi ?'}
                    </button>
                    {open && (
                      <ul className="eq-reasons">
                        {match.reasons.map(reason => <li key={reason}>{reason}</li>)}
                      </ul>
                    )}
                  </td>
                  {reviewed && (
                    <td>
                      {onReview ? (
                        <ReviewControls match={match} onReview={onReview} disabled={reviewDisabled} />
                      ) : (
                        <>
                          <StatusPill tone={final.tone}>{final.label}</StatusPill>
                          {match.reviewer_comment && <p className="eq-small eq-muted">{match.reviewer_comment}</p>}
                        </>
                      )}
                    </td>
                  )}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <p className="eq-disclaimer">ⓘ {summary.disclaimer}</p>
    </section>
  )
}
