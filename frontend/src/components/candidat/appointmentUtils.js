export const APPOINTMENT_LABELS = {
  requested: 'En attente de confirmation',
  confirmed: 'Confirmé',
  cancelled: 'Annulé',
  completed: 'Terminé',
}

export function formatDateTime(iso) {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return String(iso)
  return date.toLocaleString('fr-FR', { dateStyle: 'medium', timeStyle: 'short' })
}

/** Valeur minimale (locale) pour un input datetime-local : maintenant arrondi à la minute. */
export function minDateTimeLocal() {
  const now = new Date()
  now.setSeconds(0, 0)
  const offset = now.getTimezoneOffset()
  return new Date(now.getTime() - offset * 60000).toISOString().slice(0, 16)
}

/** Convertit une valeur datetime-local en ISO UTC, ou null si la date est absente/passée. */
export function localInputToIso(value) {
  if (!value) return { error: 'Choisissez une date et une heure.' }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return { error: 'Date invalide.' }
  if (date.getTime() <= Date.now()) return { error: 'La date doit être dans le futur.' }
  return { iso: date.toISOString() }
}
