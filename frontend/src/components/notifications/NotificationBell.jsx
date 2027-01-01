import { useEffect, useRef, useState } from 'react'
import { api } from '../../api'
import './notifications.css'

// Cloche de notifications partagée (espace candidat + espace admin).
// Les alertes sont rechargées toutes les 7 secondes et à chaque retour
// au premier plan, pour les afficher quasi en temps réel sans recharger la page.
const POLL_MS = 7000

// Icônes SVG (style « lignes fines », cohérent avec les autres icônes du site),
// colorées selon le sens de l'alerte : vert = confirmé, rouge = annulé, bleu = information.
function KindIconSvg({ color, children }) {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {children}
    </svg>
  )
}

const CALENDAR = <><rect x="3" y="4" width="18" height="18" rx="2" /><path d="M16 2v4M8 2v4M3 10h18" /></>

const KIND_ICONS = [
  ['equivalence.decision', '#b45309', <><circle cx="12" cy="9" r="5" /><path d="m9 9 2 2 4-4M8.6 13.2 6.5 21l5.5-3 5.5 3-2.1-7.8" /></>],
  ['equivalence', '#2563eb', <><path d="m17 2 4 4-4 4" /><path d="M3 11v-1a4 4 0 0 1 4-4h14M7 22l-4-4 4-4" /><path d="M21 13v1a4 4 0 0 1-4 4H3" /></>],
  ['appointment.confirmed', '#16a34a', <><circle cx="12" cy="12" r="9" /><path d="m8.5 12.5 2.5 2.5 4.5-5.5" /></>],
  ['appointment.reschedule_proposed', '#7c3aed', CALENDAR],
  ['appointment.cancelled', '#dc2626', <><circle cx="12" cy="12" r="9" /><path d="m9 9 6 6M15 9l-6 6" /></>],
  ['appointment.completed', '#16a34a', <>{CALENDAR}<path d="m9 16 2 2 4-4" /></>],
  ['appointment', '#2563eb', CALENDAR],
  ['application', '#2563eb', <><rect x="6" y="4" width="12" height="17" rx="2" /><rect x="9" y="2" width="6" height="4" rx="1" /><path d="m9 14 2 2 4-4" /></>],
]

function kindIcon(kind) {
  const found = KIND_ICONS.find(([prefix]) => (kind || '').startsWith(prefix))
  if (!found) {
    return (
      <KindIconSvg color="#2563eb">
        <path d="M18 8a6 6 0 1 0-12 0c0 7-3 8-3 8h18s-3-1-3-8" /><path d="M10.3 21a2 2 0 0 0 3.4 0" />
      </KindIconSvg>
    )
  }
  return <KindIconSvg color={found[1]}>{found[2]}</KindIconSvg>
}

function timeAgo(iso) {
  if (!iso) return ''
  const seconds = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 1000))
  if (seconds < 60) return "à l'instant"
  const minutes = Math.floor(seconds / 60)
  if (minutes < 60) return `il y a ${minutes} min`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `il y a ${hours} h`
  const days = Math.floor(hours / 24)
  return `il y a ${days} j`
}

export default function NotificationBell({ onNavigate }) {
  const [items, setItems] = useState([])
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const wrapperRef = useRef(null)

  const unread = items.filter(item => !item.is_read).length

  useEffect(() => {
    let cancelled = false
    async function load() {
      try {
        const data = await api.notifications()
        if (cancelled) return
        setItems(Array.isArray(data) ? data : [])
        setError('')
      } catch (err) {
        if (!cancelled) setError(err.message || 'Impossible de charger les notifications.')
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    load()
    const timer = setInterval(load, POLL_MS)
    function onVisible() { if (!document.hidden) load() }
    document.addEventListener('visibilitychange', onVisible)
    window.addEventListener('focus', onVisible)
    return () => {
      cancelled = true
      clearInterval(timer)
      document.removeEventListener('visibilitychange', onVisible)
      window.removeEventListener('focus', onVisible)
    }
  }, [])

  // Fermeture au clic extérieur / touche Échap.
  useEffect(() => {
    if (!open) return undefined
    function onPointerDown(event) {
      if (wrapperRef.current && !wrapperRef.current.contains(event.target)) setOpen(false)
    }
    function onKeyDown(event) { if (event.key === 'Escape') setOpen(false) }
    document.addEventListener('mousedown', onPointerDown)
    window.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('mousedown', onPointerDown)
      window.removeEventListener('keydown', onKeyDown)
    }
  }, [open])

  async function markAllRead() {
    setItems(current => current.map(item => ({ ...item, is_read: true })))
    try { await api.notificationsReadAll() } catch { /* le badge se resynchronisera au prochain chargement */ }
  }

  async function openItem(item) {
    setOpen(false)
    if (!item.is_read) {
      setItems(current => current.map(x => (x.id === item.id ? { ...x, is_read: true } : x)))
      api.notificationRead(item.id).catch(() => {})
    }
    if (item.link && onNavigate) onNavigate(item.link)
  }

  return (
    <div className="notification-bell" ref={wrapperRef}>
      <button
        type="button"
        className="notification"
        aria-label={unread ? `Notifications, ${unread} non lue${unread > 1 ? 's' : ''}` : 'Notifications'}
        aria-expanded={open}
        title="Notifications"
        onClick={() => setOpen(value => !value)}
      >
        <svg width="19" height="19" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M4 11h10l-1.2-1.7V6a3.8 3.8 0 0 0-7.6 0v3.3L4 11Zm4.2 2a1.1 1.1 0 0 0 1.6 0" /></svg>
        {unread > 0 && <span className="notification-badge" aria-hidden="true">{unread > 99 ? '99+' : unread}</span>}
      </button>

      {open && (
        <div className="notification-panel" role="dialog" aria-label="Notifications">
          <div className="notification-panel-head">
            <strong>Notifications</strong>
            {unread > 0 && (
              <button type="button" className="notification-read-all" onClick={markAllRead}>
                Tout marquer comme lu
              </button>
            )}
          </div>
          {loading ? (
            <p className="notification-empty">Chargement…</p>
          ) : error ? (
            <p className="notification-empty notification-error" role="alert">{error}</p>
          ) : items.length === 0 ? (
            <p className="notification-empty">Aucune notification pour le moment.</p>
          ) : (
            <ul className="notification-list">
              {items.map(item => (
                <li key={item.id}>
                  <button
                    type="button"
                    className={`notification-item${item.is_read ? '' : ' unread'}`}
                    onClick={() => openItem(item)}
                  >
                    <span className="notification-item-icon" aria-hidden="true">{kindIcon(item.kind)}</span>
                    <span className="notification-item-text">
                      <strong>{item.title}</strong>
                      {item.body && <small>{item.body}</small>}
                      <span className="notification-item-time">{timeAgo(item.created_at)}</span>
                    </span>
                    {!item.is_read && <span className="notification-dot" aria-label="Non lue" />}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}
