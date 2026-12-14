// Libellés et tonalités partagés par les écrans d'équivalence (SA-69)

export const MATCH_STATUS = {
  equivalent: { label: 'Équivalente', tone: 'success' },
  partiel: { label: 'Partielle', tone: 'warning' },
  non_equivalent: { label: 'Non équivalente', tone: 'danger' },
}

export const REQUEST_STATUS_TONE = {
  brouillon: 'neutral',
  soumis: 'info',
  en_revue: 'warning',
  decide: 'success',
}

export const DECISION_TONE = {
  favorable: 'success',
  favorable_partiel: 'warning',
  defavorable: 'danger',
}

export function formatDate(value) {
  if (!value) return '—'
  try {
    return new Date(value).toLocaleString('fr-FR', { dateStyle: 'medium', timeStyle: 'short' })
  } catch {
    return value
  }
}
