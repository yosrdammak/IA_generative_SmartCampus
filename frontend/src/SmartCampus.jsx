import { useEffect, useRef, useState } from 'react'
import { api, clearSession, saveSession, storedUser } from './api'
import EmptyState from './components/shared/EmptyState'
import './SmartCampus.css'
import Sidebar from './components/Sidebar'
import './components/components.css'
import AdminShell from './components/admin/AdminShell'
import './components/rag.css'
import Equivalence from './components/candidat/Equivalence'
import ApplicationManager from './components/candidat/ApplicationManager'
import AssistantActionCard from './components/candidat/AssistantActionCard'
import VoiceInput from './components/candidat/VoiceInput'
import NotificationBell from './components/notifications/NotificationBell'
import StatusBadge from './components/shared/StatusBadge'

const CURRENT_YEAR = new Date().getFullYear()
const nav = [{ id: 'dashboard', label: 'Vue d’ensemble', icon: 'home' }, { id: 'profile', label: 'Mon profil', icon: 'profile' }, { id: 'programs', label: 'Programmes', icon: 'grid' }, { id: 'orientation', label: 'Mon orientation', icon: 'spark' }, { id: 'application', label: 'Ma candidature', icon: 'check' }, { id: 'equivalence', label: 'Équivalences', icon: 'file' }, { id: 'assistant', label: 'Assistant IA', icon: 'chat' }]
function Brand() { return <div className="brand"><img src="/smartCampus logo.png" alt="SmartCampus AI" /><span>smart<span>campus</span><small>AI</small></span></div> }
function Icon({ name, size = 19 }) { const paths = { home: <path d="m3 9 6-5 6 5v6H4V9m3 6v-4h4v4" />, grid: <><rect x="3" y="3" width="5" height="5" rx="1" /><rect x="10" y="3" width="5" height="5" rx="1" /><rect x="3" y="10" width="5" height="5" rx="1" /><rect x="10" y="10" width="5" height="5" rx="1" /></>, spark: <path d="m9 2 1.2 4.8L15 8l-4.8 1.2L9 14l-1.2-4.8L3 8l4.8-1.2L9 2Z" />, check: <path d="m3 9 4 4 7-8" />, chat: <path d="M3 4.5A2.5 2.5 0 0 1 5.5 2h7A2.5 2.5 0 0 1 15 4.5v4a2.5 2.5 0 0 1-2.5 2.5H8l-4 3v-3.5A2.5 2.5 0 0 1 3 9V4.5Z" />, profile: <><circle cx="9" cy="6" r="2.5" /><path d="M4 15a5 5 0 0 1 10 0" /></>, bell: <path d="M4 11h10l-1.2-1.7V6a3.8 3.8 0 0 0-7.6 0v3.3L4 11Zm4.2 2a1.1 1.1 0 0 0 1.6 0" />, sun: <><circle cx="9" cy="9" r="3" /><path d="M9 1v2m0 12v2M1 9h2m12 0h2M3.3 3.3l1.4 1.4m8.6 8.6 1.4 1.4m0-11.4-1.4 1.4M4.7 13.3l-1.4 1.4" /></>, moon: <path d="M14.5 11.8A6 6 0 0 1 6.2 3.5 6.5 6.5 0 1 0 14.5 11.8Z" />, calendar: <><rect x="2.5" y="4" width="13" height="11" rx="2" /><path d="M2.5 7.5h13M6 2.5v3M12 2.5v3" /></>, file: <><path d="M10.5 2.5H5.5a1 1 0 0 0-1 1v11a1 1 0 0 0 1 1h7a1 1 0 0 0 1-1v-9Z" /><path d="M10.5 2.5v3h3" /></>, chevron: <path d="m7 5 4 4-4 4" /> }; return <svg className="ui-icon" width={size} height={size} viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]}</svg> }
function Theme({ theme, onClick }) { return <button className="icon-button" onClick={onClick} aria-label="Changer de thème"><Icon name={theme === 'light' ? 'moon' : 'sun'} /></button> }
export default function SmartCampus() {
  const [path, setPath] = useState(window.location.pathname)
  const route = path

  // Écouter les navigations history (pushState déclenche popstate via dispatchEvent)
  useEffect(() => {
    const onPop = () => setPath(window.location.pathname)
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [])

  useEffect(() => {
    if (route === '/candidat/qcm') {
      window.history.replaceState({}, '', '/candidat/dossier')
      setPath('/candidat/dossier')
    }
  }, [route])

  const navigate = (url) => { window.history.pushState({}, '', url); setPath(url) }

  const initialView = route.includes('/assistant') ? 'assistant' : route.includes('/qcm') || route.includes('/dossier') ? 'application' : route.includes('/orientation') ? 'orientation' : route.includes('/equivalences') ? 'equivalence' : route.includes('/programmes') ? 'programs' : route.includes('/profil') ? 'profile' : 'dashboard'
  const [user, setUser] = useState(storedUser()); const [view, setViewState] = useState(initialView); const [theme, setTheme] = useState(() => localStorage.getItem('smartcampus_theme') || 'light'); const [auth, setAuth] = useState(route === '/auth/signup' ? 'signup' : route === '/auth' ? 'login' : null)
  const [quizOrientation, setQuizOrientation] = useState('')
  const [quizConversationContext, setQuizConversationContext] = useState([])
  const setView = (nextView, suggestedOrientation = '', conversationContext = []) => {
    const paths = { dashboard: '/candidat', programs: '/candidat/programmes', orientation: '/candidat/orientation', application: '/candidat/dossier', equivalence: '/candidat/equivalences', assistant: '/candidat/assistant', profile: '/candidat/profil' }
    setQuizOrientation(nextView === 'application' ? suggestedOrientation.slice(0, 150) : '')
    setQuizConversationContext(nextView === 'application' ? conversationContext.slice(-10) : [])
    navigate(paths[nextView] || '/candidat')
    setViewState(nextView)
  }
  useEffect(() => { document.documentElement.dataset.theme = theme; localStorage.setItem('smartcampus_theme', theme) }, [theme])
  const toggle = () => setTheme(theme === 'light' ? 'dark' : 'light')
  const login = session => {
    saveSession(session)
    setUser(session.user)
    setAuth(null)
  }
  const logout = () => { clearSession(); setUser(null); navigate('/') }
  if (auth) return <Auth mode={auth} switchMode={setAuth} success={login} back={() => setAuth(null)} />
  const isCandidateRoute = path.includes('/candidat') || path.includes('/assistant')
  if (!user && isCandidateRoute) return <Auth mode="login" switchMode={setAuth} success={login} back={() => navigate('/')} />
  if (!user) return <Landing theme={theme} toggle={toggle} auth={setAuth} />
  if (user.role !== 'candidate') return <AdminShell user={user} theme={theme} toggle={toggle} logout={logout} />
  return <Candidate user={user} view={view} setView={setView} quizOrientation={quizOrientation} quizConversationContext={quizConversationContext} theme={theme} toggle={toggle} logout={logout} />
}
function Landing({ theme, toggle, auth }) { const steps = ['Conversation', 'Orientation', 'Préinscription', 'QCM & rendez-vous']; return <main className="landing"><header className="public-header"><Brand /><nav><a href="#programmes">Programmes</a><a href="#methode">Notre méthode</a><Theme theme={theme} onClick={toggle} /><button className="button ghost" onClick={() => auth('login')}>Se connecter</button><button className="button primary" onClick={() => auth('signup')}>Commencer</button></nav></header><section className="hero-section"><div className="hero-copy"><p className="eyebrow">ORIENTATION UNIVERSITAIRE · IIT × ISB × 2I2S × ISA</p><h1>Le bon parcours commence par <em>une bonne question.</em></h1><p className="hero-text">SmartCampus vous aide à comprendre vos options, clarifier votre projet et avancer vers l'admission avec des informations fiables.</p><div className="hero-actions"><button className="button primary large" onClick={() => auth('signup')}>Démarrer mon orientation ↗</button><button className="button ghost large" onClick={() => auth('login')}>Se connecter avec Google →</button></div><div className="trust-row"><span>✓ Données protégées</span><span>✓ Accompagnement humain</span><span>✓ Sources officielles</span></div></div><div className="hero-visual"><img className="hero-photo" src="/iit3.jpg" alt="Campus de l'Institut International de Technologie" /><div className="orbit orbit-one" /><div className="orbit orbit-two" /><div className="signal-card"><span className="signal-dot" /> VOTRE PROJET, EN CLAIR</div><div className="path-card"><span className="path-number">01</span><strong>Explorer</strong><span>Comprendre les parcours</span></div><div className="path-card second"><span className="path-number">02</span><strong>Choisir</strong><span>Une recommandation argumentée</span></div><div className="hero-core">SC<span>AI</span></div></div></section><section className="metrics"><div><strong>5</strong><span>étapes guidées</span></div><div><strong>4</strong><span>établissements</span></div><div><strong>100%</strong><span>votre décision</span></div><p>Un espace pensé pour<br /><b>votre prochaine étape.</b></p></section><section id="methode" className="method"><div><p className="eyebrow">UNE MÉTHODE SIMPLE</p><h2>Du premier doute<br />au projet qui avance.</h2></div><div className="method-grid">{steps.map((step, i) => <article key={step}><span>0{i + 1}</span><h3>{step}</h3><p>{['Posez vos questions en français, tunisien ou Arabizi.', 'Comparez des parcours selon votre profil.', 'Constituez votre dossier étape par étape.', 'Préparez la suite avec les équipes IIT et ISB.'][i]}</p></article>)}</div></section><section id="programmes" className="institutions"><div><p className="eyebrow">DES PARCOURS CONCRETS</p><h2>IIT ou ISB.<br /><em>Votre futur, votre choix.</em></h2></div><div className="institution-cards"><div className="institution"><img src="/iit.png" alt="Logo IIT" /><h3>Institut International de Technologie</h3><p>Préparatoire, Licence et Ingénierie pour construire une expertise solide.</p><a href="#top">Découvrir →</a></div><div className="institution isb"><img src="/instutue.jfif" alt="Campus ISB" /><h3>International School of Business</h3><p>Management, Finance et Marketing pour donner de l'impact à vos idées.</p><a href="#top">Découvrir →</a></div></div></section><footer><Brand /><div><strong>SmartCampus AI</strong><span>IIT · ISB · 2I2S · ISA · Sfax, Tunisie</span><span>© 2026 · Orientation et admission universitaire</span></div></footer></main> }
function GoogleSignIn({ onSuccess, onError, disabled }) {
  const containerRef = useRef(null)
  const [clientId, setClientId] = useState(() => (import.meta.env.VITE_GOOGLE_CLIENT_ID || '').trim())
  const [ready, setReady] = useState(false)

  useEffect(() => {
    if (clientId) return
    api.googleConfig().then(cfg => {
      if (cfg?.client_id) setClientId(cfg.client_id)
    }).catch(() => {})
  }, [clientId])

  useEffect(() => {
    if (!clientId || !containerRef.current) return
    let cancelled = false
    const renderGoogleBtn = () => {
      if (cancelled || !window.google?.accounts?.id || !containerRef.current) return false
      window.google.accounts.id.initialize({
        client_id: clientId,
        callback: async (response) => {
          if (!response?.credential) {
            onError('Autorisation Google annulée ou incomplète.')
            return
          }
          try {
            const session = await api.googleLogin(response.credential)
            onSuccess(session)
          } catch (err) {
            onError(err.message)
          }
        },
      })
      containerRef.current.innerHTML = ''
      window.google.accounts.id.renderButton(containerRef.current, {
        theme: 'outline',
        size: 'large',
        text: 'continue_with',
        shape: 'rectangular',
        locale: 'fr',
        width: 380,
      })
      setReady(true)
      return true
    }
    if (!renderGoogleBtn()) {
      const timer = setInterval(() => {
        if (renderGoogleBtn()) clearInterval(timer)
      }, 250)
      return () => { cancelled = true; clearInterval(timer) }
    }
    return () => { cancelled = true }
  }, [clientId, onSuccess, onError])

  if (clientId && ready) {
    return <div className="google-btn-wrap" ref={containerRef} />
  }

  return (
    <div className="google-auth-box">
      {clientId && <div ref={containerRef} style={{ display: 'none' }} />}
      <button
        type="button"
        className="button google-btn wide"
        disabled={disabled}
        onClick={() => onError(
          clientId
            ? 'Le service Google est en cours de chargement, veuillez réessayer dans un instant.'
            : 'Connexion Google non configurée : ajoutez GOOGLE_CLIENT_ID dans votre fichier .env, ou utilisez le formulaire ci-dessous.'
        )}
      >
        <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
          <path fill="#4285F4" d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17z" />
          <path fill="#34A853" d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24z" />
          <path fill="#FBBC05" d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14z" />
          <path fill="#EA4335" d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96z" />
        </svg>
        Continuer avec Google
      </button>
    </div>
  )
}
function Auth({ mode, switchMode, success, back }) { const signup = mode === 'signup'; const [form, setForm] = useState({ email: signup ? '' : 'candidat@demo.tn', password: '', full_name: '' }); const [error, setError] = useState(''); const [loading, setLoading] = useState(false); async function submit(event) { event.preventDefault(); setLoading(true); setError(''); try { success(signup ? await api.register(form) : await api.login(form.email, form.password)) } catch (err) { setError(err.message) } finally { setLoading(false) } } return <main className="auth-page"><div className="auth-aside"><img className="auth-image" src="/jj.jpg" alt="Étudiante dans un espace universitaire" /><div className="auth-overlay" /><div className="auth-aside-content"><button className="back-link" onClick={back}>← Retour à l'accueil</button><Brand /><div className="auth-quote"><p className="eyebrow">VOTRE PROJET MÉRITE DE LA CLARTÉ</p><h1>Chaque parcours<br /><em>commence ici.</em></h1><p>Un espace unique pour explorer, comprendre et choisir avec confiance.</p></div></div></div><div className="auth-form"><div className="form-inner"><div className="mobile-brand"><Brand /></div><p className="eyebrow">{signup ? 'CRÉER MON ESPACE' : 'BON RETOUR'}</p><h2>{signup ? 'Commencez votre parcours.' : 'Ravi de vous revoir.'}</h2><p className="muted">{signup ? 'Connectez-vous rapidement avec Google ou créez votre compte manuellement.' : 'Connectez-vous avec Google ou avec vos identifiants.'}</p><div className="google-section"><GoogleSignIn onSuccess={success} onError={setError} disabled={loading} /></div><div className="auth-divider"><span>ou manuellement par email</span></div><form onSubmit={submit}>{signup && <label>Nom complet<input required value={form.full_name} onChange={e => setForm({ ...form, full_name: e.target.value })} placeholder="Yasmine Ben Ali" /></label>}<label>Adresse email<input required type="email" value={form.email} onChange={e => setForm({ ...form, email: e.target.value })} placeholder="vous@exemple.tn" /></label><label>Mot de passe<input required minLength="8" type="password" value={form.password} onChange={e => setForm({ ...form, password: e.target.value })} placeholder="8 caractères minimum" /></label>{error && <div className="form-error">{error}</div>}<button className="button primary wide" disabled={loading}>{loading ? 'Connexion en cours…' : signup ? 'Créer mon espace →' : 'Se connecter →'}</button></form><div className="demo-box"><strong>Compte de démonstration</strong><span>{signup ? 'Ou utilisez une adresse email libre pour créer un compte.' : 'candidat@demo.tn · DemoCampus2026! (si démo activée)'}</span></div><p className="switch-auth">{signup ? 'Vous avez déjà un compte ?' : 'Pas encore de compte ?'} <button onClick={() => switchMode(signup ? 'login' : 'signup')}>{signup ? 'Se connecter' : 'Créer un compte'}</button></p></div></div></main> }
function Candidate({ user, view, setView, quizOrientation, quizConversationContext, theme, toggle, logout }) {
  const [data, setData] = useState({ programs: [], applications: [], recommendations: null, profile: null, equivalences: [] })
  const [programCatalogue, setProgramCatalogue] = useState([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => window.innerWidth < 1024)
  const [todayLabel] = useState(() => new Date().toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }).toUpperCase())

  useEffect(() => {
    Promise.all([
      api.programs(),
      api.applications(),
      api.recommendations(),
      api.programCatalogue(),
      api.profile().catch(() => null),
      api.equivalences().catch(() => []),
    ])
      .then(([programs, applications, recommendations, catalogue, profile, equivalences]) => {
        setData({ programs, applications, recommendations, profile, equivalences: Array.isArray(equivalences) ? equivalences : [] })
        setProgramCatalogue(Array.isArray(catalogue) ? catalogue : [])
        setLoadError('')
      })
      .catch(err => setLoadError(err.message))
      .finally(() => setLoading(false))
  }, [view])

  return (
    <div className={`app-shell ${view === 'dashboard' ? 'dashboard-shell' : ''} ${view === 'assistant' ? 'assistant-shell' : ''}${sidebarCollapsed ? ' sidebar-collapsed' : ''}`}>
      <Sidebar
        items={nav}
        activeView={view}
        onNavigate={setView}
        onLogout={logout}
        collapsed={sidebarCollapsed}
        onCollapseChange={setSidebarCollapsed}
      />
      <main className="workspace">
        <header className={`app-header ${view === 'dashboard' ? 'dashboard-header' : ''}`}>
          <div className="mobile-brand"><Brand /></div>
          {view === 'assistant' ? (
            <div className="assistant-page-title">
              <span className="header-assistant-orb">✦</span>
              <div>
                <h1>Assistant IA</h1>
                <p>Votre compagnon intelligent pour répondre à toutes vos questions sur SmartCampus.</p>
              </div>
            </div>
          ) : (
            <div className="app-header-title">
              <span className="app-header-icon" aria-hidden="true">
                <Icon name={nav.find(item => item.id === view)?.icon || 'profile'} size={21} />
              </span>
              <div className="app-header-copy">
                <p className="date-label">{todayLabel}</p>
                <h1>{nav.find(item => item.id === view)?.label || 'Mon profil'}</h1>
              </div>
            </div>
          )}
          <div className="header-actions">
            <div className="header-tools">
              <Theme theme={theme} onClick={toggle} />
              <NotificationBell onNavigate={setView} />
            </div>
            <span className="header-divider" aria-hidden="true" />
            <button className="profile-trigger" onClick={() => setView('profile')} title="Voir mon profil">
              <span className="avatar">{user.full_name?.slice(0, 1).toUpperCase() || 'C'}</span>
              <span className="profile-trigger-copy">
                <strong>{user.full_name?.split(' ')[0] || 'Candidat'}</strong>
                <small>{view === 'assistant' ? 'Candidat' : 'Candidat · Espace personnel'}</small>
              </span>
            </button>
          </div>
        </header>
        <div className="content">
          {loading ? (
            <div className="loading"><span />Chargement de votre espace…</div>
          ) : loadError ? (
            <div className="form-error">{loadError}</div>
          ) : view === 'dashboard' ? (
            <Dashboard user={user} data={data} setView={setView} />
          ) : view === 'programs' ? (
            <Programs programs={data.programs} filieres={programCatalogue} onApply={() => setView('application')} />
          ) : view === 'orientation' ? (
            <Orientation data={data} setView={setView} />
          ) : view === 'application' ? (
            <ApplicationManager
              data={data}
              setData={setData}
              initialOrientation={quizOrientation}
              conversationContext={quizConversationContext}
            />
          ) : view === 'equivalence' ? (
            <Equivalence />
          ) : view === 'profile' ? (
            <Profile user={user} />
          ) : (
            <Assistant setView={setView} />
          )}
        </div>
      </main>
    </div>
  )
}

const DEFAULT_INTERESTS = [
  { id: 'ai_data', label: 'Intelligence Artificielle & Data' },
  { id: 'software_web', label: 'Génie Logiciel & Web' },
  { id: 'cybersecurity', label: 'Cybersécurité & Réseaux' },
  { id: 'cloud_devops', label: 'Cloud & DevOps' },
  { id: 'embedded_iot', label: 'Systèmes Embarqués & IoT' },
  { id: 'management', label: 'Management & Entrepreneuriat' },
  { id: 'finance', label: 'Finance & Banque' },
  { id: 'marketing', label: 'Marketing Digital & Business' },
  { id: 'math_physics', label: 'Mathématiques & Sciences' },
  { id: 'commerce', label: 'Commerce International' },
  { id: 'architecture', label: 'Architecture & Design' },
  { id: 'genie_civil', label: 'Génie Civil & Construction' },
  { id: 'genie_mecanique', label: 'Génie Mécanique & Fabrication' },
  { id: 'genie_industriel', label: 'Génie Industriel & Production' },
  { id: 'genie_procedes', label: 'Génie des Procédés & Chimie' },
  { id: 'sante_infirmier', label: 'Santé & Sciences Infirmières' },
  { id: 'reseaux_systemes', label: 'Réseaux & Systèmes Informatiques' },
  { id: 'technologies_innovation', label: 'Technologies & Innovation' },
]

const INTEREST_ICONS = {
  ai_data: <><path d="M9 2v3M9 13v3M2 9h3M13 9h3" /><rect x="6" y="6" width="6" height="6" rx="1.5" /></>,
  software_web: <path d="m6 6-3 3 3 3M12 6l3 3-3 3" />,
  cybersecurity: <><path d="M9 2.5 14.5 5v4.2c0 3.2-2.2 5.5-5.5 7.3-3.3-1.8-5.5-4.1-5.5-7.3V5L9 2.5Z" /><path d="m6.5 9 1.7 1.7L11.8 7" /></>,
  cloud_devops: <path d="M4.5 14a3 3 0 0 1 0-6 4.5 4.5 0 0 1 8.7-1.2A3.2 3.2 0 0 1 13 14Z" />,
  embedded_iot: <><rect x="5" y="5" width="8" height="8" rx="1.5" /><circle cx="9" cy="9" r="1.6" /><path d="M9 5V3M9 15v-2M5 9H3M15 9h-2" /></>,
  management: <><path d="M3 14.5 7.5 10l3 3L15 8.5" /><path d="M11 8.5h4v4" /></>,
  finance: <><rect x="2.5" y="5.5" width="13" height="7" rx="1.5" /><circle cx="9" cy="9" r="1.8" /></>,
  marketing: <><circle cx="9" cy="9" r="6" /><circle cx="9" cy="9" r="2.8" /><circle cx="9" cy="9" r=".8" fill="currentColor" stroke="none" /></>,
  math_physics: <><path d="M4 4v10h10" /><path d="M4 14 14 4M7.5 14 14 7.5" /></>,
  commerce: <><circle cx="9" cy="9" r="6.5" /><path d="M2.5 9h13M9 2.5c2 2 2 11 0 13M9 2.5c-2 2-2 11 0 13" /></>,
  architecture: <><path d="M3 7 9 3l6 4" /><path d="M4.5 7v7M8 7v7M11 7v7M14.5 7v7M3 14.5h12" /></>,
  genie_civil: <><path d="M4.5 13.5a4.5 4.5 0 0 1 3-4.2V7a1.5 1.5 0 0 1 3 0v2.3a4.5 4.5 0 0 1 3 4.2" /><path d="M2.5 13.5h13" /></>,
  genie_mecanique: <><circle cx="9" cy="9" r="2.2" /><path d="M9 3v2.4M9 12.6V15M3 9h2.4M12.6 9H15M4.8 4.8l1.7 1.7M11.5 11.5l1.7 1.7M13.2 4.8l-1.7 1.7M6.5 11.5l-1.7 1.7" /></>,
  genie_industriel: <><path d="M3 15V9l4.5 2.5V9L12 11.5V6h3v9Z" /><path d="M3 15h12" /></>,
  genie_procedes: <><path d="M7 3h4M8 3v5L4.5 14a1.5 1.5 0 0 0 1.3 2h6.4a1.5 1.5 0 0 0 1.3-2L10 8V3" /><path d="M6 12h6" /></>,
  sante_infirmier: <><circle cx="9" cy="9" r="6.5" /><path d="M9 6v6M6 9h6" /></>,
  reseaux_systemes: <><circle cx="4" cy="4" r="1.8" /><circle cx="14" cy="6" r="1.8" /><circle cx="7" cy="14" r="1.8" /><path d="M5.6 5.2 12.3 5.7M5 5.8l1.4 6.4M12.6 7.6 8.4 12.6" /></>,
  technologies_innovation: <path d="M9 15.5h.01M8 13.5h2M6.8 11a4.2 4.2 0 1 1 4.4 0c-.5.4-.7.8-.7 1.4H7.5c0-.6-.2-1-.7-1.4Z" />,
}

const DEFAULT_CAMPUSES = [
  { value: 'Campus El Ons', label: 'Campus El Ons (IIT)' },
  { value: 'Campus Mharza', label: 'Campus Mharza (IIT)' },
  { value: 'Campus El OnsISB', label: 'Campus El Ons (ISB)' },
]

const SUBJECT_LABELS = {
  mathematiques: 'Mathématiques',
  physique: 'Sciences physiques (physique et chimie)',
  svt: 'Sciences de la vie et de la Terre (SVT)',
  informatique: 'Informatique',
  technique: 'Technologie',
  tp_technologie: 'Travaux pratiques de technologie',
  economie: 'Économie',
  gestion: 'Gestion',
  francais: 'Français',
  anglais: 'Anglais',
  arabe: 'Arabe',
  philosophie: 'Philosophie',
  histoire_geographie: 'Histoire-géographie',
  sport: 'Éducation physique',
  algo_prog: 'Algorithmique et programmation',
  sti: "Sciences et technologies de l'informatique (STI)",
  informatique_pratique: 'Informatique pratique',
  pensee_islamique: 'Pensée islamique',
  sciences_biologiques: 'Sciences biologiques',
  sport_theorique: 'Sport théorique',
  sport_pratique: 'Sport pratique',
}

const DEFAULT_SECTION_SUBJECTS = {
  mathematiques: [
    'mathematiques', 'physique', 'svt', 'informatique',
    'arabe', 'francais', 'anglais', 'philosophie', 'sport',
  ],
  sciences_experimentales: [
    'svt', 'physique', 'mathematiques', 'informatique',
    'arabe', 'francais', 'anglais', 'philosophie', 'sport',
  ],
  informatique: [
    'algo_prog', 'mathematiques', 'sti', 'physique',
    'informatique_pratique', 'arabe', 'francais', 'anglais',
    'philosophie', 'sport',
  ],
  sciences_techniques: [
    'technique', 'mathematiques', 'physique', 'tp_technologie',
    'informatique', 'arabe', 'francais', 'anglais', 'philosophie', 'sport',
  ],
  economie_gestion: [
    'economie', 'gestion', 'mathematiques', 'histoire_geographie',
    'informatique', 'arabe', 'francais', 'anglais', 'philosophie', 'sport',
  ],
  lettres: [
    'arabe', 'philosophie', 'histoire_geographie', 'francais',
    'anglais', 'pensee_islamique', 'informatique', 'sport',
  ],
  sport: [
    'sciences_biologiques', 'francais', 'philosophie', 'anglais',
    'mathematiques', 'physique', 'arabe', 'sport_theorique',
    'sport_pratique', 'sport',
  ],
}

// Niveaux proposés dans « Niveau d'études actuel » : chaque choix affiche
// un formulaire différent (notes du bac, diplôme licence/master, concours prépa).
const ACADEMIC_LEVELS = ['Bac', 'Licence', 'Cycle préparatoire', 'Master']
const PREPA_TRACKS = ['MP', 'PC', 'PSI', 'PTSI', 'TSI', 'BCPST', 'ATS', 'Prépa intégrée']

// Ramène une ancienne valeur libre (« Prépa 1 », « Licence 2 », « Bac+2 »…)
// vers l'une des quatre catégories affichées.
function canonicalAcademicLevel(value) {
  const text = (value || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
  if (/prepa|preparatoire|cycle preparatoire/.test(text)) return 'Cycle préparatoire'
  if (/master|mastère|mastere/.test(text)) return 'Master'
  if (/licence|bachelor/.test(text)) return 'Licence'
  if (/bac|terminale|lycee/.test(text)) return 'Bac'
  return ''
}

function Profile({ user }) {
  const [form, setForm] = useState({
    academic_level: '',
    interests: '',
    goals: '',
    preferred_language: 'fr',
    bac_section: '',
    bac_year: '',
    bac_average: '',
    subject_grades: {},
    max_budget: '',
    study_duration: '',
    city: '',
    learning_style: '',
    optional_subject_name: '',
    // Licence
    degree_name: '',
    institution: '',
    degree_year: '',
    degree_average: '',
    // Master
    master_name: '',
    master_institution: '',
    master_year: '',
    master_average: '',
    // Prépa
    prepa_track: '',
    concours_year: '',
    concours_average: '',
    concours_rank: '',
  })
  // Matières de base : séparées pour licence et master
  const [coreSubjects, setCoreSubjects] = useState([])         // licence
  const [masterSubjects, setMasterSubjects] = useState([])     // master
  const [options, setOptions] = useState({
    bac_sections: [],
    subjects: [],
    section_subjects: {},
    learning_styles: [],
    campuses: DEFAULT_CAMPUSES,
    cities: [],
    popular_interests: DEFAULT_INTERESTS,
    academic_levels: ACADEMIC_LEVELS,
    prepa_tracks: PREPA_TRACKS,
  })
  const [status, setStatus] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([api.profile(), api.profileOptions()])
      .then(([profile, opts]) => {
        setOptions(opts)
        setCoreSubjects(
          Object.entries(profile.core_subject_grades || {}).map(([name, grade]) => ({
            name, grade: String(grade),
          }))
        )
        setMasterSubjects(
          Object.entries(profile.master_subject_grades || {}).map(([name, grade]) => ({
            name, grade: String(grade),
          }))
        )
        setForm({
          ...profile,
          academic_level: canonicalAcademicLevel(profile.academic_level),
          bac_section: profile.bac_section || '',
          bac_year: profile.bac_year ?? '',
          bac_average: profile.bac_average ?? '',
          subject_grades: Object.fromEntries(
            Object.entries(profile.subject_grades || {}).map(([k, v]) => [k, String(v)])
          ),
          max_budget: profile.max_budget ?? '',
          study_duration: profile.study_duration ? String(profile.study_duration) : '',
          city: profile.city || '',
          learning_style: profile.learning_style || '',
          optional_subject_name: profile.optional_subject_name || '',
          degree_name: profile.degree_name || '',
          institution: profile.institution || '',
          degree_year: profile.degree_year ?? '',
          degree_average: profile.degree_average ?? '',
          master_name: profile.master_name || '',
          master_institution: profile.master_institution || '',
          master_year: profile.master_year ?? '',
          master_average: profile.master_average ?? '',
          prepa_track: profile.prepa_track || '',
          concours_year: profile.concours_year ?? '',
          concours_average: profile.concours_average ?? '',
          concours_rank: profile.concours_rank ?? '',
        })
      })
      .catch(err => setStatus(err.message))
      .finally(() => setLoading(false))
  }, [])

  const setGrade = (subject, value) =>
    setForm({ ...form, subject_grades: { ...form.subject_grades, [subject]: value } })

  const setCoreSubject = (index, field, value) =>
    setCoreSubjects(rows => rows.map((row, i) => (i === index ? { ...row, [field]: value } : row)))
  const addCoreSubject = () => setCoreSubjects(rows => [...rows, { name: '', grade: '' }])
  const removeCoreSubject = (index) =>
    setCoreSubjects(rows => rows.filter((_, i) => i !== index))

  const setMasterSubject = (index, field, value) =>
    setMasterSubjects(rows => rows.map((row, i) => (i === index ? { ...row, [field]: value } : row)))
  const addMasterSubject = () => setMasterSubjects(rows => [...rows, { name: '', grade: '' }])
  const removeMasterSubject = (index) =>
    setMasterSubjects(rows => rows.filter((_, i) => i !== index))

  const toggleInterest = (label) => {
    const list = (form.interests || '')
      .split(',')
      .map(s => s.trim())
      .filter(Boolean)
    const exists = list.some(item => item.toLowerCase() === label.toLowerCase())
    const next = exists
      ? list.filter(item => item.toLowerCase() !== label.toLowerCase())
      : [...list, label]
    setForm({ ...form, interests: next.join(', ') })
  }

  const isInterestSelected = (label) => {
    return (form.interests || '').toLowerCase().includes(label.toLowerCase())
  }

  async function submit(event) {
    event.preventDefault()
    setStatus('')
    const toNumber = value => (value === '' || value === null ? null : Number(value))
    try {
      await api.updateProfile({
        ...form,
        bac_section: form.bac_section || null,
        bac_year: toNumber(form.bac_year),
        bac_average: toNumber(form.bac_average),
        subject_grades: Object.fromEntries(
          Object.entries(form.subject_grades)
            .filter(([, v]) => v !== '' && v !== null && !isNaN(Number(v)))
            .map(([k, v]) => [k, Number(v)])
        ),
        max_budget: toNumber(form.max_budget),
        study_duration: form.study_duration ? Number(form.study_duration) : null,
        city: form.city || null,
        learning_style: form.learning_style || null,
        optional_subject_name: form.optional_subject_name?.trim() || null,
        degree_name: form.degree_name?.trim() || null,
        institution: form.institution?.trim() || null,
        degree_year: toNumber(form.degree_year),
        degree_average: toNumber(form.degree_average),
        core_subject_grades: Object.fromEntries(
          coreSubjects
            .filter(row => row.name?.trim() && row.grade !== '' && row.grade !== null && !isNaN(Number(row.grade)))
            .map(row => [row.name.trim(), Number(row.grade)])
        ),
        master_name: form.master_name?.trim() || null,
        master_institution: form.master_institution?.trim() || null,
        master_year: toNumber(form.master_year),
        master_average: toNumber(form.master_average),
        master_subject_grades: Object.fromEntries(
          masterSubjects
            .filter(row => row.name?.trim() && row.grade !== '' && row.grade !== null && !isNaN(Number(row.grade)))
            .map(row => [row.name.trim(), Number(row.grade)])
        ),
        prepa_track: form.prepa_track?.trim() || null,
        concours_year: toNumber(form.concours_year),
        concours_average: toNumber(form.concours_average),
        concours_rank: toNumber(form.concours_rank),
      })
      setStatus('Profil mis à jour avec succès.')
    } catch (err) {
      setStatus(err.message)
    }
  }

  if (loading) return <div className="loading"><span />Chargement de votre profil…</div>

  const interestCards = options.popular_interests?.length ? options.popular_interests : DEFAULT_INTERESTS
  const subjectMap = new Map((options.subjects || []).map(s => [s.value, s.label]))
  const currentSectionSubjects = form.bac_section
    ? (options.section_subjects?.[form.bac_section] || DEFAULT_SECTION_SUBJECTS[form.bac_section] || [])
    : []
  const isBacLevel = form.academic_level === 'Bac'
  const isLicenceLevel = form.academic_level === 'Licence'
  const isMasterLevel = form.academic_level === 'Master'
  const isDegreeLevel = isLicenceLevel || isMasterLevel
  const isPrepaLevel = form.academic_level === 'Cycle préparatoire'
  const degreeLabel = isMasterLevel ? 'Master' : 'Licence'
  // Le bac est demandé pour tous les niveaux
  const showBacSection = Boolean(form.academic_level)

  return (
    <section className="profile-page">
      <div className="page-intro">
        <p className="eyebrow">VOTRE IDENTITÉ & PROJET</p>
        <h2>Un profil qui vous<br /><em>ressemble.</em></h2>
        <p>Ces informations permettent à SmartCampus d’affiner ses recommandations et de mieux comprendre votre projet.</p>
      </div>

      <form className="panel profile-form" onSubmit={submit}>
        <div className="profile-heading">
          <div className="profile-avatar">{user.full_name?.slice(0, 1) || 'C'}</div>
          <div>
            <h3>{user.full_name}</h3>
            <p>{user.email}</p>
          </div>
        </div>

        {/* Informations générales */}
        <div className="profile-grid">
          <label>
            Niveau d’études actuel
            <select
              value={form.academic_level}
              onChange={e => setForm({ ...form, academic_level: e.target.value })}
            >
              <option value="">— Choisir votre niveau —</option>
              {(options.academic_levels?.length ? options.academic_levels : ACADEMIC_LEVELS).map(level => (
                <option key={level} value={level}>{level}</option>
              ))}
            </select>
            <small className="field-hint">Selon votre choix, le formulaire ci-dessous s’adapte (notes du bac, diplôme, concours de prépa…)</small>
          </label>
          <label>
            Langue préférée pour l'orientation
            <select
              value={form.preferred_language}
              onChange={e => setForm({ ...form, preferred_language: e.target.value })}
            >
              <option value="fr">Français</option>
              <option value="en">Anglais</option>
            </select>
          </label>
        </div>

        {/* Centres d'intérêt sous forme de cartes cliquables */}
        <div className="profile-section">
          <div className="section-head-with-badge">
            <div>
              <p className="eyebrow">CENTRES D’INTÉRÊT</p>
              <h3>Sélectionnez vos centres d'intérêt</h3>
            </div>
            <span className="badge-pill">Cartes cliquables</span>
          </div>
          <p className="profile-hint">Cliquez sur les cartes pour ajouter ou retirer des domaines d'affinité. Vous pouvez aussi compléter le champ texte ci-dessous.</p>
          <div className="interest-cards-grid">
            {interestCards.map(item => {
              const selected = isInterestSelected(item.label)
              return (
                <button
                  type="button"
                  key={item.id || item.label}
                  className={`interest-card ${selected ? 'selected' : ''}`}
                  onClick={() => toggleInterest(item.label)}
                >
                  <span className="interest-icon" aria-hidden="true"><svg width="20" height="20" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">{INTEREST_ICONS[item.id] || INTEREST_ICONS.ai_data}</svg></span>
                  <span className="interest-label">{item.label}</span>
                  <span className="interest-badge">{selected ? '✓ Sélectionné' : '+ Ajouter'}</span>
                </button>
              )
            })}
          </div>
          <label className="interests-custom-field">
            Centres d'intérêt saisis (complétez librement)
            <textarea
              value={form.interests}
              onChange={e => setForm({ ...form, interests: e.target.value })}
              placeholder="Sélectionnez des cartes ci-dessus ou ajoutez d'autres mots-clés : IA, Big Data, Robotique..."
            />
          </label>
        </div>

        {/* Champ libre pour l'objectif professionnel, exploité par l'assistant */}
        <div className="profile-section">
          <div className="section-head-with-badge">
            <div>
              <p className="eyebrow">OBJECTIF PROFESSIONNEL</p>
              <h3>Quel est votre projet de carrière ?</h3>
            </div>
            <span className="badge-ai">✦ Exploité par l'assistant IA</span>
          </div>
          <p className="profile-hint">
            Décrivez en quelques phrases le métier, le rôle ou le projet d'avenir que vous visez (ex : ingénieur en IA, créateur de startup, expert en cybersécurité, consultant financier...). L'assistant IA exploitera directement ce texte pour orienter ses réponses et ses propositions.
          </p>
          <label>
            Objectif professionnel (champ libre)
            <textarea
              className="goals-textarea"
              value={form.goals}
              onChange={e => setForm({ ...form, goals: e.target.value })}
              placeholder="Ex : Je veux devenir ingénieur en intelligence artificielle pour concevoir des applications intelligentes et rejoindre un centre de recherche ou une entreprise innovante..."
            />
          </label>
        </div>

        {/* Contraintes de budget, durée, lieu et pédagogie */}
        <div className="profile-section">
          <div className="section-head-with-badge">
            <div>
              <p className="eyebrow">CONTRAINTES & PRÉFÉRENCES</p>
              <h3>Budget, durée d'études, lieu et pédagogie</h3>
            </div>
            <span className="badge-pill">Filtres & Pondérations</span>
          </div>
          <p className="profile-hint">
            Ces critères permettent d'éliminer d'emblée les cursus hors de votre portée financière ou géographique, et de pondérer le score de recommandation en fonction de votre style d'apprentissage.
          </p>
          <div className="profile-grid four">
            <label>
              Budget annuel max (DT)
              <input
                type="number"
                min="0"
                step="100"
                value={form.max_budget}
                onChange={e => setForm({ ...form, max_budget: e.target.value })}
                placeholder="Ex. 6000"
              />
              <small className="field-hint">Frais de scolarité annuels max (DT)</small>
            </label>
            <label>
              Durée d'études souhaitée
              <select
                value={form.study_duration}
                onChange={e => setForm({ ...form, study_duration: e.target.value })}
              >
                <option value="">— Indifférente —</option>
                <option value="2">2 ans (Prépa)</option>
                <option value="3">3 ans (Licence)</option>
                <option value="3">3 ans (Cycle d'ingénieur)</option>
              </select>
              <small className="field-hint">Durée visée du parcours</small>
            </label>
            <label>
              Ville / Campus
              <select
                value={form.city}
                onChange={e => setForm({ ...form, city: e.target.value })}
              >
                <option value="">— Indifférent (Tous les campus) —</option>
                {(options.campuses?.length ? options.campuses : DEFAULT_CAMPUSES).map(c => (
                  <option key={c.value} value={c.value}>{c.label}</option>
                ))}
              </select>
              <small className="field-hint">Campus ou ville souhaitée</small>
            </label>
            <label>
              Préférence pédagogique
              <select
                value={form.learning_style}
                onChange={e => setForm({ ...form, learning_style: e.target.value })}
              >
                <option value="">— Indifférente —</option>
                <option value="pratique">🛠️ Pratique (projets, TP, tech)</option>
                <option value="theorique">📚 Théorique (sciences, concepts)</option>
                <option value="mixte">⚖️ Équilibré (mixte)</option>
              </select>
              <small className="field-hint">Style d'apprentissage</small>
            </label>
          </div>
        </div>

        {!form.academic_level && (
          <div className="section-empty-hint">
            <span className="hint-icon">ℹ️</span>
            <span>Veuillez sélectionner votre <strong>Niveau d’études actuel</strong> ci-dessus pour afficher les informations correspondantes (notes du bac, diplôme ou concours de prépa).</span>
          </div>
        )}

        {showBacSection && (
        <>
        {/* Baccalauréat — affiché pour tous les niveaux */}
        <div className="profile-section">
          <p className="eyebrow">BACCALAURÉAT</p>
          <p className="profile-hint">
            {isBacLevel
              ? 'Votre section et votre moyenne permettent de ne proposer que des parcours accessibles avec votre niveau réel.'
              : 'Renseignez votre baccalauréat d\'origine — ces informations sont utilisées pour vérifier les prérequis d\'admission même si vous avez un diplôme supérieur.'}
          </p>
          <div className="profile-grid three">
            <label>
              Section du bac
              <select
                value={form.bac_section}
                onChange={e => setForm({ ...form, bac_section: e.target.value })}
              >
                <option value="">— Choisir —</option>
                {options.bac_sections.map(s => (
                  <option key={s.value} value={s.value}>{s.label}</option>
                ))}
              </select>
            </label>
            <label>
              Année d’obtention
              <input
                type="number"
                min="1980"
                max={CURRENT_YEAR + 1}
                value={form.bac_year}
                onChange={e => setForm({ ...form, bac_year: e.target.value })}
                placeholder={String(CURRENT_YEAR)}
              />
            </label>
            <label>
              Moyenne (/20)
              <input
                type="number"
                min="0"
                max="20"
                step="0.01"
                value={form.bac_average}
                onChange={e => setForm({ ...form, bac_average: e.target.value })}
                placeholder="Ex. 13.75"
              />
            </label>
          </div>
        </div>

        {/* Notes par matière */}
        <div className="profile-section">
          <p className="eyebrow">NOTES PAR MATIÈRE</p>
          <p className="profile-hint">
            Renseignez les matières de votre section du baccalauréat (sur 20). Les notes ≥ 14 sont considérées comme des points forts.
          </p>
          {!form.bac_section ? (
            <div className="section-empty-hint">
              <span className="hint-icon">ℹ️</span>
              <span>Veuillez sélectionner votre <strong>Section du bac</strong> ci-dessus pour afficher la liste des matières correspondantes.</span>
            </div>
          ) : (
            <>
              <div className="grades-grid">
                {currentSectionSubjects
                  .filter(subKey => subKey !== 'matiere_optionnelle')
                  .map(subKey => {
                    const label = subjectMap.get(subKey) || SUBJECT_LABELS[subKey] || subKey
                    return (
                      <label key={subKey}>
                        {label}
                        <input
                          type="number"
                          min="0"
                          max="20"
                          step="0.25"
                          value={form.subject_grades[subKey] ?? ''}
                          onChange={e => setGrade(subKey, e.target.value)}
                          placeholder="—"
                        />
                      </label>
                    )
                  })}
              </div>

              <div className="optional-subject-box">
                <div className="optional-subject-header">
                  <strong>Langue étrangère ou matière optionnelle</strong>
                  <small>Selon l'épreuve choisie (ex : Italien, Allemand, Espagnol, Chinois, Musique...)</small>
                </div>
                <div className="optional-subject-fields">
                  <label>
                    Nom de l'option ou de la langue
                    <input
                      type="text"
                      value={form.optional_subject_name || ''}
                      onChange={e => setForm({ ...form, optional_subject_name: e.target.value })}
                      placeholder="Ex. Italien, Allemand, Espagnol, Musique..."
                    />
                  </label>
                  <label>
                    Note (/20)
                    <input
                      type="number"
                      min="0"
                      max="20"
                      step="0.25"
                      value={form.subject_grades['matiere_optionnelle'] ?? ''}
                      onChange={e => setGrade('matiere_optionnelle', e.target.value)}
                      placeholder="—"
                    />
                  </label>
                </div>
              </div>
            </>
          )}
        </div>
        </>
        )}

        {/* Licence / Master : diplôme obtenu et matières de base */}
        {isDegreeLevel && (
        <>
        <div className="profile-section">
          <p className="eyebrow">LICENCE</p>
          <p className="profile-hint">Indiquez votre licence — établissement, filière, moyenne et année d’obtention.</p>
          <div className="profile-grid three">
            <label>
              Licence (filière / diplôme)
              <input
                type="text"
                value={form.degree_name || ''}
                onChange={e => setForm({ ...form, degree_name: e.target.value })}
                placeholder="Ex. Licence en informatique"
              />
            </label>
            <label>
              Faculté / Université / École
              <input
                type="text"
                value={form.institution || ''}
                onChange={e => setForm({ ...form, institution: e.target.value })}
                placeholder="Ex. Faculté des sciences de Sfax"
              />
            </label>
            <label>
              Année d’obtention
              <input
                type="number"
                min="1980"
                max={CURRENT_YEAR + 1}
                value={form.degree_year}
                onChange={e => setForm({ ...form, degree_year: e.target.value })}
                placeholder={String(CURRENT_YEAR)}
              />
            </label>
            <label>
              Moyenne de la licence (/20)
              <input
                type="number"
                min="0"
                max="20"
                step="0.01"
                value={form.degree_average}
                onChange={e => setForm({ ...form, degree_average: e.target.value })}
                placeholder="Ex. 13.75"
              />
            </label>
          </div>
        </div>

        <div className="profile-section">
          <p className="eyebrow">MATIÈRES — LICENCE</p>
          <p className="profile-hint">
            Renseignez vos notes dans les matières principales de votre licence (sur 20). Les notes ≥ 14 sont considérées comme des points forts.
          </p>
          {coreSubjects.length === 0 ? (
            <div className="section-empty-hint">
              <span className="hint-icon">ℹ️</span>
              <span>Aucune matière de base ajoutée pour le moment. Cliquez sur « Ajouter une matière » pour saisir vos notes.</span>
            </div>
          ) : (
            <div className="core-subjects-list">
              {coreSubjects.map((row, index) => (
                <div className="core-subject-row" key={index}>
                  <label>
                    Matière
                    <input
                      type="text"
                      value={row.name}
                      onChange={e => setCoreSubject(index, 'name', e.target.value)}
                      placeholder="Ex. Algorithmique, Bases de données…"
                    />
                  </label>
                  <label>
                    Note (/20)
                    <input
                      type="number"
                      min="0"
                      max="20"
                      step="0.25"
                      value={row.grade}
                      onChange={e => setCoreSubject(index, 'grade', e.target.value)}
                      placeholder="—"
                    />
                  </label>
                  <button
                    type="button"
                    className="icon-button core-subject-remove"
                    onClick={() => removeCoreSubject(index)}
                    aria-label={`Retirer ${row.name || 'cette matière'}`}
                    title="Retirer cette matière"
                  >×</button>
                </div>
              ))}
            </div>
          )}
          <button type="button" className="button ghost core-subject-add" onClick={addCoreSubject}>
            + Ajouter une matière
          </button>
        </div>
        </>
        )}


        {/* Master : infos master + matieres */}
        {isMasterLevel && (
        <>
        <div className="profile-section">
          <p className="eyebrow">MASTER</p>
          <p className="profile-hint">Indiquez votre master — filiere, etablissement, moyenne et annee d'obtention.</p>
          <div className="profile-grid three">
            <label>
              Master (filiere / diplome)
              <input
                type="text"
                value={form.master_name || ''}
                onChange={e => setForm({ ...form, master_name: e.target.value })}
                placeholder="Ex. Mastere en intelligence artificielle"
              />
            </label>
            <label>
              Faculte / Universite / Ecole
              <input
                type="text"
                value={form.master_institution || ''}
                onChange={e => setForm({ ...form, master_institution: e.target.value })}
                placeholder="Ex. ENET'Com Sfax"
              />
            </label>
            <label>
              Annee d'obtention (ou en cours)
              <input
                type="number"
                min="1980"
                max={CURRENT_YEAR + 2}
                value={form.master_year || ''}
                onChange={e => setForm({ ...form, master_year: e.target.value })}
                placeholder={String(CURRENT_YEAR)}
              />
            </label>
            <label>
              Moyenne du master (/20)
              <input
                type="number"
                min="0"
                max="20"
                step="0.01"
                value={form.master_average || ''}
                onChange={e => setForm({ ...form, master_average: e.target.value })}
                placeholder="Ex. 14.50"
              />
            </label>
          </div>
        </div>
        <div className="profile-section">
          <p className="eyebrow">MATIERES — MASTER</p>
          <p className="profile-hint">Renseignez vos notes dans les matieres principales de votre master (sur 20).</p>
          {masterSubjects.length === 0 ? (
            <div className="section-empty-hint">
              <span className="hint-icon">i</span>
              <span>Aucune matiere ajoutee. Cliquez sur Ajouter une matiere.</span>
            </div>
          ) : (
            <div className="core-subjects-list">
              {masterSubjects.map((row, index) => (
                <div className="core-subject-row" key={index}>
                  <label>
                    Matiere
                    <input
                      type="text"
                      value={row.name}
                      onChange={e => setMasterSubject(index, 'name', e.target.value)}
                      placeholder="Ex. Machine Learning, NLP..."
                    />
                  </label>
                  <label>
                    Note (/20)
                    <input
                      type="number"
                      min="0"
                      max="20"
                      step="0.25"
                      value={row.grade}
                      onChange={e => setMasterSubject(index, 'grade', e.target.value)}
                      placeholder="--"
                    />
                  </label>
                  <button
                    type="button"
                    className="icon-button core-subject-remove"
                    onClick={() => removeMasterSubject(index)}
                    title="Retirer"
                  >x</button>
                </div>
              ))}
            </div>
          )}
          <button type="button" className="button ghost core-subject-add" onClick={addMasterSubject}>
            + Ajouter une matiere
          </button>
        </div>
        </>
        )}

        {/* Cycle préparatoire : concours d’entrée */}
        {isPrepaLevel && (
        <div className="profile-section">
          <p className="eyebrow">CYCLE PRÉPARATOIRE</p>
          <p className="profile-hint">Indiquez votre résultat au concours d’entrée en cycle préparatoire : moyenne, rang, filière de prépa et année du concours.</p>
          <div className="profile-grid three">
            <label>
              Filière de prépa
              <input
                type="text"
                value={form.prepa_track || ''}
                onChange={e => setForm({ ...form, prepa_track: e.target.value })}
                placeholder="Ex. MP, PC, PSI, TSI…"
                list="prepa-tracks"
              />
              <datalist id="prepa-tracks">
                {(options.prepa_tracks?.length ? options.prepa_tracks : PREPA_TRACKS).map(track => (
                  <option key={track} value={track} />
                ))}
              </datalist>
            </label>
            <label>
              Année du concours
              <input
                type="number"
                min="1980"
                max={CURRENT_YEAR + 1}
                value={form.concours_year}
                onChange={e => setForm({ ...form, concours_year: e.target.value })}
                placeholder={String(CURRENT_YEAR)}
              />
            </label>
            <label>
              Moyenne au concours (/20)
              <input
                type="number"
                min="0"
                max="20"
                step="0.01"
                value={form.concours_average}
                onChange={e => setForm({ ...form, concours_average: e.target.value })}
                placeholder="Ex. 15.25"
              />
            </label>
            <label>
              Rang au concours
              <input
                type="number"
                min="1"
                step="1"
                value={form.concours_rank}
                onChange={e => setForm({ ...form, concours_rank: e.target.value })}
                placeholder="Ex. 42"
              />
            </label>
          </div>
        </div>
        )}

        {status && (
          <div className={status.includes('succès') ? 'success-box' : 'form-error'}>
            {status}
          </div>
        )}

        <button className="button primary">Enregistrer mon profil <span>→</span></button>
      </form>
    </section>
  )
}
const DASH_EQ_TONES = { brouillon: 'neutral', soumis: 'info', en_revue: 'warning', decide: 'success' }
const DASH_DECISION_TONES = { favorable: 'success', favorable_partiel: 'warning', defavorable: 'danger' }

function DashIcon({ name, size = 18 }) {
  const paths = {
    user: <><circle cx="9" cy="6" r="2.6" /><path d="M3.8 15.5a5.2 5.2 0 0 1 10.4 0" /></>,
    spark: <path d="m9 2 1.3 4.7L15 8l-4.7 1.3L9 14l-1.3-4.7L3 8l4.7-1.3L9 2Z" />,
    doc: <><path d="M5 2.5h5l3 3v10H5z" /><path d="M10 2.5v3h3M7 8.5h4M7 11h4" /></>,
    check: <path d="m3.2 9.2 3.7 3.7L14.8 5" />,
    cap: <><path d="m2 6.8 7-3.3 7 3.3-7 3.3-7-3.3Z" /><path d="M5 8.8v3.1c0 1 1.8 1.9 4 1.9s4-.9 4-1.9V8.8M16 6.8v4.4" /></>,
    calendar: <><rect x="3" y="4.5" width="12" height="10.5" rx="2" /><path d="M6 2.5v3M12 2.5v3M3 8h12" /></>,
    arrow: <path d="M3.5 9h11m-4-4 4 4-4 4" />,
    swap: <><path d="M4 6.5h9l-2.5-2.5M14 11.5H5l2.5 2.5" /></>,
    grid: <><rect x="3" y="3" width="5" height="5" rx="1" /><rect x="10" y="3" width="5" height="5" rx="1" /><rect x="3" y="10" width="5" height="5" rx="1" /><rect x="10" y="10" width="5" height="5" rx="1" /></>,
    chat: <path d="M3 4.5A2.5 2.5 0 0 1 5.5 2h7A2.5 2.5 0 0 1 15 4.5v4a2.5 2.5 0 0 1-2.5 2.5H8l-4 3v-3.5A2.5 2.5 0 0 1 3 9V4.5Z" />,
  }
  return <svg className="dash-svg" width={size} height={size} viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]}</svg>
}

function Dashboard({ user, data, setView }) {
  const firstName = user.full_name?.split(' ')[0] || 'vous'
  const profile = data.profile || {}
  const applications = data.applications || []
  const equivalences = data.equivalences || []
  const recommendationsResult = data.recommendations || {}
  const recommendations = recommendationsResult.recommendations || []
  const recommendationCount = recommendations.length
  const topRecommendation = recommendations[0] || null
  const hasRecommendations = recommendationsResult.status === 'ready' && recommendationCount > 0

  const [now] = useState(() => new Date())
  const hour = now.getHours()
  const greeting = hour < 12 ? 'Bonjour' : hour < 18 ? 'Bon après-midi' : 'Bonsoir'
  const todayLabel = now.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })

  const subjectGradeCount = Object.keys(profile.subject_grades || {}).length
  const profileChecks = [
    { label: 'Section du bac', done: Boolean(profile.bac_section), hint: 'Pour vérifier les prérequis' },
    { label: 'Moyenne du bac', done: profile.bac_average !== null && profile.bac_average !== undefined && profile.bac_average !== '', hint: 'Pour pondérer la compatibilité' },
    { label: 'Notes par matière', done: subjectGradeCount > 0, hint: 'Pour affiner les scores' },
    { label: 'Centres d’intérêt', done: Boolean((profile.interests || '').trim()), hint: 'Pour cibler les parcours' },
    { label: 'Niveau d’études', done: Boolean((profile.academic_level || '').trim()), hint: 'Pour situer votre parcours' },
  ]
  const completedChecks = profileChecks.filter(item => item.done).length
  const profileCompletion = data.profile ? Math.round((completedChecks / profileChecks.length) * 100) : 0
  const missingProfileLabels = recommendationsResult.missing_profile_fields || []

  const applicationCount = applications.length
  const inactiveStatuses = ['rejete', 'refusé', 'refuse', 'annule', 'annulé', 'cancelled', 'rejected']
  const acceptedStatuses = ['accepte', 'accepté', 'inscrit', 'admis', 'accepted', 'admitted']
  const activeApplications = applications.filter(app => !inactiveStatuses.includes(String(app.status || '').toLowerCase()))
  const acceptedApplication = applications.find(app => acceptedStatuses.includes(String(app.status || '').toLowerCase()))
  const appointmentProposal = applications.find(app => app.appointment?.proposed_at && app.appointment.status !== 'cancelled')
  const hasActiveAppointment = applications.some(app => app.appointment && app.appointment.status !== 'cancelled')
  const nextAppointment = applications
    .map(app => ({ app, appointment: app.appointment }))
    .filter(({ appointment }) => appointment && !['cancelled', 'completed'].includes(appointment.status))
    .sort((a, b) => new Date(a.appointment.scheduled_at) - new Date(b.appointment.scheduled_at))[0] || null
  const equivalenceCount = equivalences.length
  const pendingEquivalences = equivalences.filter(item => ['soumis', 'en_revue'].includes(item.status)).length

  const formatShortDate = value => {
    if (!value) return '—'
    const date = new Date(value)
    if (Number.isNaN(date.getTime())) return '—'
    return date.toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' })
  }
  const formatDateTime = value => {
    if (!value) return '—'
    const date = new Date(value)
    if (Number.isNaN(date.getTime())) return '—'
    return date.toLocaleString('fr-FR', { dateStyle: 'medium', timeStyle: 'short' })
  }

  let heroText
  if (!data.profile || profileCompletion < 60 || recommendationsResult.status === 'profile_required') {
    heroText = 'Bienvenue dans votre espace d’orientation. Complétez votre profil pour recevoir des recommandations fiables et adaptées à votre projet.'
  } else if (applicationCount > 0) {
    heroText = `Votre dossier avance : ${applicationCount} candidature${applicationCount > 1 ? 's' : ''} enregistrée${applicationCount > 1 ? 's' : ''}. Retrouvez ici vos prochaines étapes et l’état de vos démarches.`
  } else if (hasRecommendations) {
    heroText = `${recommendationCount} parcours correspondent à votre profil. Explorez vos recommandations puis lancez votre préinscription en toute sérénité.`
  } else {
    heroText = 'Votre espace est prêt. Consultez les formations disponibles et avancez à votre rythme dans votre projet d’études.'
  }

  let nextAction
  if (!data.profile || profileCompletion < 60 || recommendationsResult.status === 'profile_required') {
    nextAction = { icon: 'user', eyebrow: 'PRIORITÉ DU MOMENT', title: 'Complétez votre profil', text: 'Quelques informations suffisent pour obtenir des recommandations fiables et personnalisées.', action: 'Compléter mon profil', view: 'profile', tone: 'profile' }
  } else if (recommendationsResult.status === 'no_match') {
    nextAction = { icon: 'spark', eyebrow: 'PRIORITÉ DU MOMENT', title: 'Ajustez vos préférences', text: 'Aucun parcours ne correspond à vos critères actuels. Revoyez vos contraintes ou explorez le catalogue.', action: 'Ajuster mon profil', view: 'profile', tone: 'spark' }
  } else if (!hasRecommendations) {
    nextAction = { icon: 'spark', eyebrow: 'PRIORITÉ DU MOMENT', title: 'Découvrez vos compatibilités', text: 'Votre profil est prêt. Consultez les formations qui correspondent le mieux à votre projet.', action: 'Voir mon orientation', view: 'orientation', tone: 'spark' }
  } else if (appointmentProposal) {
    nextAction = { icon: 'calendar', eyebrow: 'ACTION REQUISE', title: 'Répondez à la proposition de rendez-vous', text: `L’administration propose un nouveau créneau pour ${appointmentProposal.program_name || 'votre candidature'}.`, action: 'Voir le rendez-vous', view: 'application', tone: 'calendar' }
  } else if (!applicationCount) {
    nextAction = { icon: 'cap', eyebrow: 'PROCHAINE ÉTAPE', title: 'Choisissez votre formation', text: `${recommendationCount} parcours compatible${recommendationCount > 1 ? 's' : ''} vous attend${recommendationCount > 1 ? 'ent' : ''}. Lancez votre préinscription en quelques étapes.`, action: 'Voir mes recommandations', view: 'orientation', tone: 'cap' }
  } else if (!hasActiveAppointment) {
    nextAction = { icon: 'calendar', eyebrow: 'PROCHAINE ÉTAPE', title: 'Planifiez votre rendez-vous', text: 'Votre préinscription est enregistrée. Choisissez un créneau pour échanger avec les admissions.', action: 'Gérer ma candidature', view: 'application', tone: 'calendar' }
  } else {
    nextAction = { icon: 'check', eyebrow: 'PROCHAINE ÉTAPE', title: 'Suivez votre candidature', text: 'Consultez l’avancement de vos dossiers, votre QCM et vos rendez-vous.', action: 'Voir ma candidature', view: 'application', tone: 'check' }
  }

  const profileDone = profileCompletion >= 100
  const orientationDone = hasRecommendations
  const applicationStarted = applicationCount > 0
  const applicationDone = Boolean(acceptedApplication)
  const steps = [
    {
      id: 'profile',
      number: 1,
      title: 'Profil',
      state: profileDone ? 'done' : 'current',
      caption: profileDone ? 'Terminé' : `${profileCompletion}% renseigné`,
      detail: profileDone ? 'Toutes les informations clés sont renseignées.' : `${completedChecks}/${profileChecks.length} informations clés complétées.`,
      icon: 'user',
      view: 'profile',
    },
    {
      id: 'orientation',
      number: 2,
      title: 'Orientation',
      state: orientationDone ? 'done' : (profileCompletion >= 60 ? 'current' : 'todo'),
      caption: orientationDone ? 'Terminé' : (profileCompletion >= 60 ? 'En cours' : 'À venir'),
      detail: orientationDone ? `${recommendationCount} parcours compatible${recommendationCount > 1 ? 's' : ''}` : (recommendationsResult.status === 'profile_required' ? 'Complétez d’abord votre profil.' : 'Explorez vos options personnalisées.'),
      icon: 'spark',
      view: 'orientation',
    },
    {
      id: 'application',
      number: 3,
      title: 'Candidature',
      state: applicationDone ? 'done' : (applicationStarted ? 'current' : 'todo'),
      caption: applicationDone ? 'Acceptée' : (applicationStarted ? 'En cours' : 'À venir'),
      detail: applicationStarted ? `${applicationCount} dossier${applicationCount > 1 ? 's' : ''} déposé${applicationCount > 1 ? 's' : ''}` : 'Déposez votre première préinscription.',
      icon: 'cap',
      view: 'application',
    },
    {
      id: 'admission',
      number: 4,
      title: 'Admission',
      state: applicationDone ? 'done' : (applicationStarted ? 'current' : 'todo'),
      caption: applicationDone ? 'Admis' : (applicationStarted ? 'En instruction' : 'À venir'),
      detail: applicationDone ? 'Votre admission est confirmée.' : (applicationStarted ? (nextAppointment ? `Rendez-vous : ${formatShortDate(nextAppointment.appointment.scheduled_at)}` : 'Suivez les décisions de l’administration.') : 'La décision finale appartient à l’administration.'),
      icon: 'check',
      view: 'application',
    },
  ]
  const journeyProgress = Math.round((((profileCompletion / 100) + (orientationDone ? 1 : (profileCompletion >= 60 ? .45 : 0)) + (applicationDone ? 1 : (applicationStarted ? .55 : 0)) + (acceptedApplication ? 1 : (applicationStarted ? .25 : 0))) / 4) * 100)

  const stats = [
    { label: 'Recommandations', value: hasRecommendations ? recommendationCount : '—', hint: hasRecommendations ? `parcours compatible${recommendationCount > 1 ? 's' : ''}` : 'à découvrir', icon: 'spark', tone: 'violet', view: 'orientation' },
    { label: 'Candidatures', value: applicationCount, hint: applicationCount ? `${activeApplications.length} dossier${activeApplications.length > 1 ? 's' : ''} actif${activeApplications.length > 1 ? 's' : ''}` : 'aucune préinscription', icon: 'cap', tone: 'blue', view: 'application' },
    { label: 'Équivalences', value: equivalenceCount, hint: equivalenceCount ? (pendingEquivalences ? `${pendingEquivalences} en cours d’examen` : `${equivalenceCount} dossier${equivalenceCount > 1 ? 's' : ''}`) : 'aucune demande', icon: 'swap', tone: 'teal', view: 'equivalence' },
    { label: 'Profil', value: `${profileCompletion}%`, hint: profileDone ? 'profil complet' : `${profileChecks.length - completedChecks} info${profileChecks.length - completedChecks > 1 ? 's' : ''} à ajouter`, icon: 'user', tone: 'amber', view: 'profile' },
  ]

  const activityItems = [
    ...applications.map(app => ({
      key: `app-${app.id}`,
      kind: 'application',
      kindLabel: 'Candidature',
      icon: 'cap',
      title: app.program_name || 'Formation',
      subtitle: [app.program_institution, app.created_at ? `Déposée le ${formatShortDate(app.created_at)}` : null].filter(Boolean).join(' · '),
      status: app.status,
      detail: app.appointment && app.appointment.status !== 'cancelled' ? `Rendez-vous : ${formatDateTime(app.appointment.scheduled_at)}` : null,
      view: 'application',
      date: app.created_at,
    })),
    ...equivalences.map(item => {
      const tone = item.status === 'decide' && item.decision ? (DASH_DECISION_TONES[item.decision] || 'success') : (DASH_EQ_TONES[item.status] || 'neutral')
      return {
        key: `eq-${item.id}`,
        kind: 'equivalence',
        kindLabel: 'Équivalence',
        icon: 'swap',
        title: item.program ? `${item.program.institution} · ${item.program.name}` : `Dossier n°${item.id}`,
        subtitle: `Dossier n°${item.id}${item.origin_program ? ` · ${item.origin_program}` : ''}`,
        statusLabel: item.decision_label || item.status_label || item.status,
        tone,
        detail: item.recognition_rate !== null && item.recognition_rate !== undefined ? `Pré-analyse : ${Math.round(item.recognition_rate * 100)} % de matières reconnues` : null,
        view: 'equivalence',
        date: item.updated_at || item.submitted_at,
      }
    }),
  ]
    .sort((a, b) => {
      const ta = a.date ? new Date(a.date).getTime() : 0
      const tb = b.date ? new Date(b.date).getTime() : 0
      return (Number.isNaN(tb) ? 0 : tb) - (Number.isNaN(ta) ? 0 : ta)
    })
    .slice(0, 4)

  let emptyReco
  if (recommendationsResult.status === 'catalogue_empty') {
    emptyReco = { title: 'Le catalogue arrive bientôt', text: 'Aucune formation n’est publiée pour le moment. Revenez prochainement pour découvrir les parcours disponibles.', action: 'Voir les programmes', view: 'programs' }
  } else if (recommendationsResult.status === 'no_match') {
    emptyReco = { title: 'Aucun parcours ne correspond encore', text: 'Vos critères actuels excluent toutes les formations publiées. Ajustez vos préférences pour élargir vos possibilités.', action: 'Ajuster mes préférences', view: 'profile' }
  } else if (recommendationsResult.status === 'profile_required' || profileCompletion < 60) {
    emptyReco = { title: 'Vos recommandations arrivent bientôt', text: 'Complétez votre profil pour découvrir les formations les plus compatibles avec votre projet.', action: 'Compléter mon profil', view: 'profile' }
  } else {
    emptyReco = { title: 'Explorez les formations disponibles', text: 'Parcourez le catalogue en attendant vos recommandations personnalisées.', action: 'Voir les programmes', view: 'programs' }
  }

  return (
    <div className="dash-page">
      <section className="dash-hero">
        <span className="dash-hero-glow dash-hero-glow--one" aria-hidden="true" />
        <span className="dash-hero-glow dash-hero-glow--two" aria-hidden="true" />
        <div className="dash-hero-copy">
          <span className="dash-hero-date"><DashIcon name="calendar" size={14} /> {todayLabel}</span>
          <h2>{greeting}, <em>{firstName}</em> <span className="dash-wave" aria-hidden="true">✦</span></h2>
          <p>{heroText}</p>
          <div className="dash-hero-actions">
            <button className="button primary large" onClick={() => setView(nextAction.view)}>
              <DashIcon name={nextAction.icon} size={16} /> {nextAction.action} <DashIcon name="arrow" size={15} />
            </button>
            <button className="button ghost large" onClick={() => setView('programs')}>
              <DashIcon name="grid" size={15} /> Explorer les programmes
            </button>
          </div>
          <div className="dash-hero-meta">
            <span><strong>{data.programs?.length || 0}</strong> formations publiées</span>
            <i aria-hidden="true" />
            <span><strong>{hasRecommendations ? recommendationCount : '—'}</strong> compatibilités</span>
            <i aria-hidden="true" />
            <span><strong>{applicationCount}</strong> candidature{applicationCount > 1 ? 's' : ''}</span>
          </div>
        </div>
        <div className="dash-hero-side">
          <div className="dash-progress-ring" style={{ '--progress': `${profileCompletion * 3.6}deg` }} role="img" aria-label={`Profil complété à ${profileCompletion}%`}>
            <div className="dash-progress-ring-inner">
              <strong>{profileCompletion}%</strong>
              <span>profil complété</span>
            </div>
          </div>
          <p>
            {profileCompletion === 100
              ? 'Votre profil est complet : vos recommandations sont précises.'
              : `Encore ${profileChecks.length - completedChecks} information${profileChecks.length - completedChecks > 1 ? 's' : ''} pour affiner vos recommandations.`}
          </p>
          <button className="dash-hero-profile-link" onClick={() => setView('profile')}>
            {profileCompletion === 100 ? 'Voir mon profil' : 'Compléter mon profil'} <DashIcon name="arrow" size={13} />
          </button>
        </div>
      </section>

      <section className="dash-stats" aria-label="Indicateurs clés">
        {stats.map(stat => (
          <button type="button" className={`dash-stat dash-stat--${stat.tone}`} key={stat.label} onClick={() => setView(stat.view)}>
            <span className="dash-stat-icon"><DashIcon name={stat.icon} size={18} /></span>
            <span className="dash-stat-body">
              <span className="dash-stat-label">{stat.label}</span>
              <strong>{stat.value}</strong>
              <small>{stat.hint}</small>
            </span>
            <span className="dash-stat-arrow"><DashIcon name="arrow" size={14} /></span>
          </button>
        ))}
      </section>

      <div className="dash-main-grid">
        <section className="dash-panel dash-journey">
          <div className="dash-panel-head">
            <div>
              <p className="eyebrow">PARCOURS D’ADMISSION</p>
              <h3>Votre progression</h3>
            </div>
            <div className="dash-journey-total"><strong>{journeyProgress}%</strong><span>global</span></div>
          </div>
          <div className="dash-progress-bar" role="progressbar" aria-valuenow={journeyProgress} aria-valuemin="0" aria-valuemax="100">
            <span style={{ width: `${journeyProgress}%` }} />
          </div>
          <div className="dash-steps">
            {steps.map(step => (
              <button type="button" key={step.id} className={`dash-step dash-step--${step.state}`} onClick={() => setView(step.view)}>
                <span className="dash-step-marker">{step.state === 'done' ? <DashIcon name="check" size={15} /> : `0${step.number}`}</span>
                <span className="dash-step-copy">
                  <span className="dash-step-top"><strong>{step.title}</strong><em>{step.caption}</em></span>
                  <small>{step.detail}</small>
                </span>
              </button>
            ))}
          </div>
        </section>

        <section className={`dash-next dash-next--${nextAction.tone}`}>
          <span className="dash-next-orb"><DashIcon name={nextAction.icon} size={20} /></span>
          <p className="eyebrow">{nextAction.eyebrow}</p>
          <h3>{nextAction.title}</h3>
          <p>{nextAction.text}</p>
          <button className="dash-next-button" onClick={() => setView(nextAction.view)}>
            {nextAction.action} <DashIcon name="arrow" size={15} />
          </button>
        </section>
      </div>

      <div className="dash-content-grid">
        <div className="dash-column-main">
          <section className="dash-panel dash-reco-panel">
            <div className="dash-panel-head">
              <div>
                <p className="eyebrow">MEILLEURE COMPATIBILITÉ</p>
                <h3>Votre parcours suggéré</h3>
              </div>
              <button className="dash-link" onClick={() => setView('orientation')}>Tout voir <DashIcon name="arrow" size={14} /></button>
            </div>
            {topRecommendation ? (
              <div className="dash-reco">
                <div className="dash-reco-score" style={{ '--score': `${Math.max(0, Math.min(100, topRecommendation.score || 0)) * 3.6}deg` }} aria-label={`Compatibilité ${topRecommendation.score}%`}>
                  <div><strong>{topRecommendation.score}%</strong><span>match</span></div>
                </div>
                <div className="dash-reco-body">
                  <div className="dash-reco-tags">
                    <span className="tag">{topRecommendation.program.institution}</span>
                    {topRecommendation.program.category && <span className="feature-pill">{topRecommendation.program.category}</span>}
                  </div>
                  <h4>{topRecommendation.label || topRecommendation.program.name}</h4>
                  <p>{topRecommendation.program.description || 'Un parcours aligné avec votre profil et votre projet professionnel.'}</p>
                  <div className="dash-reco-facts">
                    {topRecommendation.program.annual_tuition != null && <span>{topRecommendation.program.annual_tuition} DT/an</span>}
                    {topRecommendation.program.duration_years && <span>{topRecommendation.program.duration_years} an{topRecommendation.program.duration_years > 1 ? 's' : ''}</span>}
                    {topRecommendation.program.city && <span>{topRecommendation.program.city}</span>}
                  </div>
                  {(topRecommendation.matching_keywords || []).length > 0 && (
                    <div className="keywords">
                      {(topRecommendation.matching_keywords || []).slice(0, 4).map(word => <span key={word}>✓ {word}</span>)}
                    </div>
                  )}
                  <div className="dash-reco-actions">
                    <button className="button primary" onClick={() => setView('orientation')}>Voir mes recommandations <DashIcon name="arrow" size={14} /></button>
                    <button className="button ghost" onClick={() => setView('application')}>Se préinscrire</button>
                  </div>
                </div>
              </div>
            ) : (
              <div className="dash-reco-empty">
                <span className="dash-reco-empty-icon"><DashIcon name="spark" size={22} /></span>
                <div>
                  <strong>{emptyReco.title}</strong>
                  <p>{emptyReco.text}</p>
                </div>
                <button className="button primary" onClick={() => setView(emptyReco.view)}>{emptyReco.action}</button>
              </div>
            )}
          </section>

          <section className="dash-panel dash-activity-panel">
            <div className="dash-panel-head">
              <div>
                <p className="eyebrow">EN UN COUP D’ŒIL</p>
                <h3>Mes démarches</h3>
              </div>
              {activityItems.length > 0 && <button className="dash-link" onClick={() => setView('application')}>Tout gérer <DashIcon name="arrow" size={14} /></button>}
            </div>
            {activityItems.length > 0 ? (
              <div className="dash-activity-list">
                {activityItems.map(item => (
                  <button type="button" className="dash-activity-item" key={item.key} onClick={() => setView(item.view)}>
                    <span className={`dash-activity-icon dash-activity-icon--${item.kind}`}><DashIcon name={item.icon} size={17} /></span>
                    <span className="dash-activity-main">
                      <span className="dash-activity-kind">{item.kindLabel}</span>
                      <strong>{item.title}</strong>
                      <small>{item.subtitle}</small>
                      {item.detail && <em>{item.detail}</em>}
                    </span>
                    <span className="dash-activity-side">
                      {item.kind === 'application'
                        ? <StatusBadge status={item.status} />
                        : <span className={`status-badge status-${item.tone}`}>{item.statusLabel}</span>}
                      <DashIcon name="arrow" size={15} />
                    </span>
                  </button>
                ))}
              </div>
            ) : (
              <div className="dash-activity-empty">
                <span><DashIcon name="doc" size={22} /></span>
                <div>
                  <strong>Aucune démarche en cours</strong>
                  <p>Commencez par une préinscription ou une demande d’équivalence : vous suivrez ensuite leur avancement ici.</p>
                </div>
                <div className="dash-activity-empty-actions">
                  <button className="button primary" onClick={() => setView('application')}>Nouvelle préinscription</button>
                  <button className="button ghost" onClick={() => setView('equivalence')}>Demande d’équivalence</button>
                </div>
              </div>
            )}
          </section>
        </div>

        <aside className="dash-column-side">
          <section className="dash-panel dash-profile-panel">
            <div className="dash-panel-head">
              <div>
                <p className="eyebrow">MON PROFIL</p>
                <h3>Informations clés</h3>
              </div>
              <span className="dash-panel-percent">{profileCompletion}%</span>
            </div>
            <ul className="dash-checklist">
              {profileChecks.map(item => (
                <li key={item.label} className={item.done ? 'done' : ''}>
                  <span className="dash-check-dot">{item.done ? <DashIcon name="check" size={12} /> : ''}</span>
                  <span>
                    <strong>{item.label}</strong>
                    <small>{item.done ? 'Renseigné' : item.hint}</small>
                  </span>
                </li>
              ))}
            </ul>
            {missingProfileLabels.length > 0 && (
              <p className="dash-missing-note">Pour affiner l’orientation : <strong>{missingProfileLabels.join(', ')}</strong>.</p>
            )}
            <button className="button ghost wide" onClick={() => setView('profile')}>
              {profileDone ? 'Modifier mon profil' : 'Compléter mon profil'} <DashIcon name="arrow" size={14} />
            </button>
          </section>

          <section className="dash-panel dash-links-panel">
            <div className="dash-panel-head">
              <div>
                <p className="eyebrow">ACCÈS RAPIDES</p>
                <h3>Continuer</h3>
              </div>
            </div>
            <div className="dash-quick-links">
              <button type="button" onClick={() => setView('programs')}>
                <span className="dash-link-icon dash-link-icon--violet"><DashIcon name="grid" size={17} /></span>
                <span><strong>Programmes</strong><small>{data.programs?.length || 0} formations publiées</small></span>
                <DashIcon name="arrow" size={14} />
              </button>
              <button type="button" onClick={() => setView('assistant')}>
                <span className="dash-link-icon dash-link-icon--blue"><DashIcon name="chat" size={17} /></span>
                <span><strong>Assistant IA</strong><small>Une question ? Posez-la ici</small></span>
                <DashIcon name="arrow" size={14} />
              </button>
              <button type="button" onClick={() => setView('equivalence')}>
                <span className="dash-link-icon dash-link-icon--teal"><DashIcon name="swap" size={17} /></span>
                <span><strong>Équivalences</strong><small>{equivalenceCount ? `${equivalenceCount} demande${equivalenceCount > 1 ? 's' : ''}` : 'Faire reconnaître un parcours'}</small></span>
                <DashIcon name="arrow" size={14} />
              </button>
            </div>
          </section>
        </aside>
      </div>
    </div>
  )
}

function Programs({ programs, filieres, onApply }) {
  const [query, setQuery] = useState('')
  const [institution, setInstitution] = useState('all')

  const programByName = new Map()
  programs.forEach(program => programByName.set(program.name.trim().toLowerCase(), program))

  const usedProgramIds = new Set()
  const cards = filieres.map(filiere => {
    const program = programByName.get(filiere.label.trim().toLowerCase()) || null
    if (program) usedProgramIds.add(program.id)
    const orientations = filiere.orientations || []
    const options = filiere.options || []
    const searchText = [
      filiere.label,
      filiere.description,
      filiere.niveau,
      filiere.etablissement,
      ...orientations.flatMap(o => [o.label, ...(o.options || []).map(x => x.label)]),
      ...options.map(x => x.label),
      program?.description,
      program?.category,
    ].filter(Boolean).join(' ').toLowerCase()
    return { key: `filiere-${filiere.id}`, filiere, program, orientations, options, searchText }
  })
  programs
    .filter(program => !usedProgramIds.has(program.id))
    .forEach(program => {
      cards.push({
        key: `program-${program.id}`,
        filiere: null,
        program,
        orientations: [],
        options: [],
        searchText: [program.name, program.description, program.category, program.institution].filter(Boolean).join(' ').toLowerCase(),
      })
    })

  const visibleCards = cards.filter(card => {
    const cardInstitution = card.program?.institution || card.filiere?.etablissement
    if (institution !== 'all' && cardInstitution !== institution) return false
    const q = query.trim().toLowerCase()
    return !q || card.searchText.includes(q)
  })

  const institutionsCount = new Set(
    cards.map(card => card.program?.institution || card.filiere?.etablissement).filter(Boolean)
  ).size

  return (
    <>
      <div className="page-intro split programs-intro">
        <div>
          <p className="eyebrow">IIT × ISB × 2I2S × ISA</p>
          <h2>Des formations qui ouvrent<br /><em>plusieurs chemins.</em></h2>
          <p>Explorez les filières et programmes proposés par nos établissements partenaires.</p>
        </div>
        <div className="programs-stats" aria-label="Résumé du catalogue">
          <div className="program-stat">
            <span className="program-stat-num">01</span>
            <div><strong>{filieres.length}</strong><small>Filières</small></div>
          </div>
          <div className="program-stat">
            <span className="program-stat-num">02</span>
            <div><strong>{programs.length}</strong><small>Formations publiées</small></div>
          </div>
          <div className="program-stat">
            <span className="program-stat-num">03</span>
            <div><strong>{institutionsCount || 2}</strong><small>Établissements</small></div>
          </div>
        </div>
      </div>

      <section aria-labelledby="programs-catalogue-title">
        <div className="section-title programs-toolbar">
          <div>
            <p className="eyebrow">PARCOURS DISPONIBLES</p>
            <h3 id="programs-catalogue-title">Catalogue des formations</h3>
          </div>
          <div className="programs-filters">
            <label className="programs-search">
              <svg width="15" height="15" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true"><circle cx="8" cy="8" r="5" /><path d="m16.5 16.5-3.8-3.8" /></svg>
              <input
                value={query}
                onChange={event => setQuery(event.target.value)}
                placeholder="Rechercher une filière, un parcours…"
                aria-label="Rechercher dans le catalogue"
              />
            </label>
            <div className="programs-institutions" role="group" aria-label="Filtrer par établissement">
              {[['all', 'Tous'], ['IIT', 'IIT'], ['ISB', 'ISB'], ['2I2S', '2I2S'], ['ISA', 'ISA']].map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  className={institution === value ? 'active' : ''}
                  aria-pressed={institution === value}
                  onClick={() => setInstitution(value)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        </div>

        {visibleCards.length ? (
          <div className="program-grid programs-grid">
            {visibleCards.map(card => {
              const { filiere, program } = card
              const institutionLabel = program?.institution || filiere?.etablissement
              const level = filiere?.niveau || program?.category
              const title = filiere?.label || program?.name
              const description = filiere?.description || program?.description
              const optionCount = card.orientations.reduce((count, o) => count + (o.options?.length || 0), 0) + card.options.length
              return (
                <article className="program-card programs-card" key={card.key}>
                  <div className="program-top">
                    <span className={`tag ${institutionLabel === 'ISB' ? 'orange' : institutionLabel === '2I2S' ? 'teal' : institutionLabel === 'ISA' ? 'violet' : ''}`}>{institutionLabel}</span>
                    {level && <span className="filiere-level">{level}</span>}
                  </div>
                  <h3>{title}</h3>
                  <p className="programs-desc">{description || 'Un parcours conçu pour développer vos compétences et votre projet professionnel.'}</p>
                  <div className="program-features-row">
                    {program?.duration_years && <span className="feature-pill">{program.duration_years} an{program.duration_years > 1 ? 's' : ''}</span>}
                    {program?.annual_tuition && <span className="feature-pill">{program.annual_tuition} DT/an</span>}
                    {program?.city && <span className="feature-pill">{program.city}</span>}
                    {program?.learning_style && <span className="feature-pill capitalize">{program.learning_style}</span>}
                  </div>
                  {(card.orientations.length > 0 || card.options.length > 0) && (
                    <div className="programs-paths">
                      {card.orientations.map(orientation => (
                        <div className="programs-path" key={orientation.id}>
                          <strong>{orientation.label}</strong>
                          {orientation.options?.length > 0 && (
                            <span>{orientation.options.map(option => option.label).join(' · ')}</span>
                          )}
                        </div>
                      ))}
                      {card.options.map(option => (
                        <div className="programs-path" key={option.id}>
                          <strong>{option.label}</strong>
                        </div>
                      ))}
                    </div>
                  )}
                  <div className="program-meta programs-meta">
                    <span>{optionCount ? `${optionCount} option${optionCount > 1 ? 's' : ''}` : program ? 'Formation publiée' : 'Filière ouverte'}</span>
                    {onApply && (
                      <button type="button" className="programs-apply" onClick={onApply}>
                        Postuler →
                      </button>
                    )}
                  </div>
                </article>
              )
            })}
          </div>
        ) : (
          <Empty text={query || institution !== 'all' ? 'Aucun parcours ne correspond à votre recherche. Essayez un autre mot-clé ou établissement.' : 'Aucune filière ou programme publié pour le moment.'} />
        )}
      </section>
    </>
  )
}

function Orientation({ data, setView }) {
  const result = data.recommendations || {}
  const recommendations = result.recommendations || []
  const excluded = result.excluded || []
  const missing = result.missing_profile_fields || []
  const emptyMessage = {
    catalogue_empty: 'Aucune formation n’est publiée actuellement.',
    profile_required: 'Complétez votre profil pour recevoir des recommandations.',
    no_match: 'Aucune formation publiée ne correspond à vos critères actuels.',
  }[result.status] || 'Aucune recommandation disponible.'
  const hasConstraintsScore = recommendations.some(r => r.breakdown?.constraints > 0)
  const parts = [
    ['interests', 'Intérêts & projet', 40],
    ['subjects', 'Matières clés', 40],
    ['average', 'Moyenne du bac', 20],
    ...(hasConstraintsScore ? [['constraints', 'Contraintes & préférences', 20]] : []),
  ]

  return (
    <>
      <div className="page-intro split">
        <div>
          <p className="eyebrow">ORIENTATION PERSONNALISÉE</p>
          <h2>Des pistes pour<br /><em>vous projeter.</em></h2>
        </div>
        <div className="disclaimer">✦ <span>{result.disclaimer}</span></div>
      </div>
      {missing.length > 0 && (
        <div className="profile-missing">
          <span>Pour une compatibilité plus précise, complétez : <strong>{missing.join(', ')}</strong>.</span>
          <button className="text-button" onClick={() => setView('profile')}>Compléter mon profil <span>→</span></button>
        </div>
      )}
      <div className="recommendation-grid">
        {recommendations.map((item, i) => (
          <article className="recommendation panel" key={item.program.id}>
            <div className="recommendation-head">
              <span className="rank">0{i + 1}</span>
              <span className="tag">{item.program.institution}</span>
            </div>
            <h3>{item.label || item.program.name}</h3>
            <p>{item.program.description}</p>
            <div className="program-features-row">
              {item.recommendation === 'recommended' && <span className="feature-pill">Recommandé</span>}
              {item.recommendation === 'possible' && <span className="feature-pill">Possible</span>}
              {item.program.annual_tuition != null && <span className="feature-pill">{item.program.annual_tuition} DT/an</span>}
              {item.program.duration_years && <span className="feature-pill">{item.program.duration_years} ans</span>}
              {item.program.city && <span className="feature-pill">{item.program.city}</span>}
              {item.program.learning_style && <span className="feature-pill capitalize">{item.program.learning_style}</span>}
            </div>
            <div className="score">
              <div className="score-ring"><strong>{item.score}%</strong></div>
              <span>compatibilité<br /><small>indicative & pondérée</small></span>
            </div>
            <div className="score-breakdown">
              {parts.map(([key, label, max]) => (
                <div key={key}>
                  <span>{label}<b>{item.breakdown[key] ?? 0}/{max}</b></span>
                  <i><em style={{ width: `${Math.min(100, ((item.breakdown[key] ?? 0) / max) * 100)}%` }} /></i>
                </div>
              ))}
            </div>
            <div className="keywords">
              {item.strengths.map(s => <span key={s}>✓ {s.startsWith('✓') ? s.replace(/^✓\s*/, '') : s}</span>)}
              {item.weaknesses.map(s => <span className="weak" key={s}>! À renforcer : {s}</span>)}
              {item.matching_keywords.slice(0, 3).map(word => <span key={word}>✓ {word}</span>)}
            </div>
          </article>
        ))}
      </div>
      {!recommendations.length && (
        <Empty text={emptyMessage} />
      )}
      {excluded.length > 0 && (
        <div className="excluded-list panel">
          <p className="eyebrow">PARCOURS NON PROPOSÉS (CONTRAINTES OU PRÉREQUIS)</p>
          {excluded.map(item => (
            <div key={item.program.id}>
              <strong>{item.program.institution} — {item.label || item.program.name}</strong>
              <span>{item.reasons.join(' · ')}</span>
            </div>
          ))}
        </div>
      )}
    </>
  )
}

function formatDuration(seconds) {
  if (seconds == null || Number.isNaN(Number(seconds))) return ''
  const total = Math.round(Number(seconds))
  const mins = Math.floor(total / 60)
  const secs = total % 60
  return `${mins} min ${String(secs).padStart(2, '0')} s`
}

const orientationQuestion = 'Quelles formations correspondent à mon profil ?'

function Assistant({ setView }) {
  const [conversationId, setConversationId] = useState(null)
  const [historyLoading, setHistoryLoading] = useState(true)
  const [history, setHistory] = useState([])
  const [historyOpen, setHistoryOpen] = useState(false)
  const [historyError, setHistoryError] = useState('')
  const [deletingConversationId, setDeletingConversationId] = useState(null)
  const [pendingDeleteConversation, setPendingDeleteConversation] = useState(null)
  const [deleteError, setDeleteError] = useState('')
  const [expandedSources, setExpandedSources] = useState(null)
  const [messages, setMessages] = useState([
    { sender: 'assistant', text: 'Bonjour ! Je suis votre assistant SmartCampus. Posez-moi vos questions sur les formations IIT, ISB, 2I2S et ISA ou sur votre projet professionnel.' },
  ])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [thinkingSeconds, setThinkingSeconds] = useState(0)
  const [candidateProfile, setCandidateProfile] = useState(null)
  const [showScrollDown, setShowScrollDown] = useState(false)
  const messagesRef = useRef(null)
  const followLatestMessage = useRef(true)

  useEffect(() => {
    api.conversations()
      .then(items => {
        setHistory(items)
        if (items.length) {
          setConversationId(items[0].id)
          setMessages(items[0].messages)
        }
      })
      .catch(err => setMessages([{ sender: 'assistant', text: err.message }]))
      .finally(() => setHistoryLoading(false))

    api.profile()
      .then(setCandidateProfile)
      .catch(() => {})
  }, [])

  useEffect(() => {
    const element = messagesRef.current
    if (!element) return undefined

    function updateScrollState() {
      const atBottom = element.scrollHeight - element.scrollTop - element.clientHeight < 48
      followLatestMessage.current = atBottom
      setShowScrollDown(!atBottom)
    }

    element.addEventListener('scroll', updateScrollState, { passive: true })
    updateScrollState()
    return () => element.removeEventListener('scroll', updateScrollState)
  }, [])

  useEffect(() => {
    const element = messagesRef.current
    if (element && followLatestMessage.current) {
      element.scrollTo({ top: element.scrollHeight, behavior: 'smooth' })
    }
  }, [messages, sending])

  useEffect(() => {
    if (!sending) {
      setThinkingSeconds(0)
      return undefined
    }
    const startedAt = Date.now()
    const timer = setInterval(() => {
      setThinkingSeconds((Date.now() - startedAt) / 1000)
    }, 200)
    return () => clearInterval(timer)
  }, [sending])

  function startNewChat() {
    setConversationId(null)
    setMessages([
      { sender: 'assistant', text: 'Bonjour ! Je suis votre assistant SmartCampus. Posez-moi vos questions sur les formations IIT, ISB, 2I2S et ISA ou sur votre projet professionnel.' },
    ])
    setInput('')
    setExpandedSources(null)
    setHistoryOpen(false)
    setHistoryError('')
    followLatestMessage.current = true
  }

  function openQuiz(suggestedOrientation = '') {
    const conversationContext = messages
      .filter(message => message.sender === 'user')
      .slice(-10)
      .map(message => message.text)
    setView('application', suggestedOrientation, conversationContext)
  }

  async function toggleHistory() {
    if (historyOpen) {
      setHistoryOpen(false)
      return
    }

    setHistoryOpen(true)
    setHistoryLoading(true)
    setHistoryError('')
    try {
      setHistory(await api.conversations())
    } catch (err) {
      setHistoryError(err.message || "Impossible de charger l'historique.")
    } finally {
      setHistoryLoading(false)
    }
  }

  function conversationTitle(conversation) {
    const firstUserMessage = conversation?.messages?.find(message => message.sender === 'user')
    return firstUserMessage?.text || 'Conversation sans message'
  }

  function requestDeleteConversation(conversation, event) {
    event?.stopPropagation()
    event?.preventDefault()
    setDeleteError('')
    setPendingDeleteConversation(conversation)
  }

  function cancelDeleteConversation() {
    if (deletingConversationId !== null) return
    setPendingDeleteConversation(null)
    setDeleteError('')
  }

  async function confirmDeleteConversation() {
    const conversation = pendingDeleteConversation
    if (!conversation || deletingConversationId !== null) return
    setDeletingConversationId(conversation.id)
    setDeleteError('')
    try {
      await api.deleteConversation(conversation.id)
      setHistory(current => current.filter(item => item.id !== conversation.id))
      setPendingDeleteConversation(null)
      if (conversation.id === conversationId) {
        // La conversation affichée vient d'être supprimée : repartir d'un nouvel échange.
        setConversationId(null)
        setMessages([
          { sender: 'assistant', text: 'Bonjour ! Je suis votre assistant SmartCampus. Posez-moi vos questions sur les formations IIT, ISB, 2I2S et ISA ou sur votre projet professionnel.' },
        ])
        setExpandedSources(null)
        followLatestMessage.current = true
      }
    } catch (err) {
      setDeleteError(err.message || 'Impossible de supprimer cette conversation.')
    } finally {
      setDeletingConversationId(null)
    }
  }

  // Fermeture de la modale de confirmation avec la touche Échap.
  useEffect(() => {
    if (!pendingDeleteConversation) return undefined
    function onKeyDown(event) {
      if (event.key === 'Escape') cancelDeleteConversation()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pendingDeleteConversation, deletingConversationId])

  function openConversation(conversation) {
    setConversationId(conversation.id)
    setMessages(conversation.messages)
    setExpandedSources(null)
    setHistoryOpen(false)
    followLatestMessage.current = true
  }

  function scrollToLatestMessage() {
    const element = messagesRef.current
    if (!element) return
    followLatestMessage.current = true
    element.scrollTo({ top: element.scrollHeight, behavior: 'smooth' })
  }

  async function send(text = input) {
    const question = text.trim()
    if (!question || sending || historyLoading) return
    setMessages(current => [...current, { sender: 'user', text: question }])
    setInput('')
    setSending(true)
    try {
      const result = await api.ragChat(question, conversationId)
      setConversationId(result.conversation_id)
      setMessages(current => [...current, {
        sender: 'assistant',
        text: result.reply,
        generation_seconds: result.generation_seconds,
        sources: result.sources || [],
        mode: result.mode || 'rag',
        action: result.action || null,
      }])
    } catch (err) {
      setMessages(current => [...current, { sender: 'assistant', text: err.message }])
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="assistant-layout">
      <div className="assistant-main-column">
        <section className="assistant-hero">
          <div className="assistant-hero-copy">
            <span className="assistant-hero-tag"><span>✦</span> SmartCampus AI</span>
            <h2>Votre espace d'orientation interactive</h2>
            <p>Posez vos questions : l'assistant exploite votre profil, votre objectif professionnel et les formations officielles.</p>
            <div className="assistant-hero-actions">
              <button type="button" className="assistant-hero-primary" onClick={startNewChat} disabled={sending || historyLoading}>
                <span>▣</span> Nouvelle discussion
              </button>
              <button type="button" className="assistant-hero-secondary" onClick={() => openQuiz()}>
                <span>✓</span> Créer mon QCM personnalisé
              </button>
              <button
                type="button"
                className="assistant-hero-secondary"
                onClick={toggleHistory}
                disabled={sending}
                aria-expanded={historyOpen}
              >
                <span>◷</span> Historique
              </button>
            </div>
          </div>
          <div className="assistant-hero-art" aria-hidden="true">
            <svg viewBox="0 0 250 190" role="presentation">
              <ellipse cx="145" cy="168" rx="91" ry="12" fill="#9fc6ff" opacity=".45" />
              <path d="M56 148h135l-17 19H73z" fill="#1749c5" />
              <path d="m75 146 12-45h83l17 45z" fill="#2465ea" />
              <path d="m87 141 8-32h65l11 32z" fill="#0b225a" />
              <circle cx="137" cy="72" r="44" fill="#eef7ff" stroke="#8ebcff" strokeWidth="5" />
              <rect x="101" y="52" width="72" height="48" rx="19" fill="#092352" />
              <path d="M113 72q8-11 16 0M145 72q8-11 16 0" fill="none" stroke="#45e3ff" strokeWidth="4" strokeLinecap="round" />
              <path d="M128 85q9 8 18 0" fill="none" stroke="#45e3ff" strokeWidth="3" strokeLinecap="round" />
              <path d="M118 33 104 18l36-10 44 14-32 13z" fill="#08215a" />
              <path d="m104 18 1 11 34 12 1-19z" fill="#1749c5" />
              <path d="M182 29v34" stroke="#f0aa18" strokeWidth="3" />
              <circle cx="182" cy="67" r="5" fill="#f0aa18" />
              <rect x="36" y="69" width="48" height="35" rx="13" fill="#fff" />
              <path d="m63 102 8 10 3-10" fill="#fff" />
              <circle cx="51" cy="86" r="3" fill="#3e82f5" />
              <circle cx="61" cy="86" r="3" fill="#3e82f5" />
              <circle cx="71" cy="86" r="3" fill="#3e82f5" />
              <path d="m210 43 4 11 11 4-11 4-4 11-4-11-11-4 11-4z" fill="#4ab7ff" />
              <path d="m71 36 3 8 8 3-8 3-3 8-3-8-8-3 8-3z" fill="#fff" />
            </svg>
          </div>
        </section>
      <div className="chat panel">
        {historyOpen && (
          <aside className="chat-history" aria-label="Historique des conversations">
            <div className="chat-history-head">
              <strong>Vos conversations</strong>
              <button type="button" onClick={() => setHistoryOpen(false)} aria-label="Fermer l'historique">×</button>
            </div>
            {historyLoading ? (
              <p className="chat-history-empty">Chargement de l'historique…</p>
            ) : historyError ? (
              <p className="chat-history-error" role="alert">{historyError}</p>
            ) : history.length ? (
              <div className="chat-history-list">
                {history.map(conversation => {
                  const firstUserMessage = conversation.messages.find(message => message.sender === 'user')
                  const title = firstUserMessage?.text || 'Conversation sans message'
                  return (
                    <div
                      className={`chat-history-row${conversation.id === conversationId ? ' active' : ''}`}
                      key={conversation.id}
                    >
                      <button
                        type="button"
                        className="chat-history-item"
                        onClick={() => openConversation(conversation)}
                        disabled={sending || deletingConversationId === conversation.id}
                      >
                        <strong>{title.length > 58 ? `${title.slice(0, 58)}…` : title}</strong>
                        <span>{conversation.messages.length} message{conversation.messages.length === 1 ? '' : 's'}</span>
                      </button>
                      <button
                        type="button"
                        className="chat-history-delete"
                        onClick={event => requestDeleteConversation(conversation, event)}
                        disabled={sending || deletingConversationId === conversation.id}
                        aria-label={`Supprimer la conversation : ${title}`}
                        title="Supprimer cette discussion"
                      >×</button>
                    </div>
                  )
                })}
              </div>
            ) : (
              <p className="chat-history-empty">Aucune conversation enregistrée.</p>
            )}
          </aside>
        )}
        <div className="messages-wrap">
          <div className="messages" ref={messagesRef}>
            {messages.map((message, i) => (
            <div dir="auto" className={`message ${message.sender}${message.action ? ' has-action' : ''}`} key={i}>
              <span>{message.sender === 'assistant' ? '✦' : <svg width="16" height="16" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><circle cx="9" cy="6" r="3" /><path d="M3.5 16a5.5 5.5 0 0 1 11 0" /></svg>}</span>
              <div>
                <p>{message.text}</p>
                {message.action && (
                  <AssistantActionCard action={message.action} onNavigate={setView} />
                )}
                {message.sender === 'assistant' && (
                  <small>
                    {({ rag_error: 'RAG indisponible', orientation: 'Catalogue des formations', action: 'Démarche accompagnée' })[message.mode] || 'Assistant SmartCampus'}
                    {message.generation_seconds != null ? ` · Généré en ${formatDuration(message.generation_seconds)}` : ''}
                  </small>
                )}
                {message.sender === 'assistant' && message.mode === 'orientation' && (
                  <button
                    type="button"
                    className="sources-toggle link-btn"
                    onClick={() => openQuiz(message.text)}
                  >
                    Créer un QCM sur cette orientation 
                  </button>
                )}
                <br></br>
                {message.sender === 'assistant' && message.sources?.length > 0 && (
                  <>
                    <button
                      className="sources-toggle link-btn"
                      onClick={() => setExpandedSources(expandedSources === i ? null : i)}
                      aria-expanded={expandedSources === i}
                    >
                      {expandedSources === i ? 'Masquer les sources' : `${message.sources.length} source${message.sources.length > 1 ? 's' : ''}`}
                    </button>
                    {expandedSources === i && (
                      <ul className="sources-list" aria-label="Sources utilisées">
                        {message.sources.map(source => (
                          <li className="source-item" key={`${source.id}-${source.document}`}>
                            <strong>{source.id}</strong> — {source.titre}
                            <span className="source-cat"> · {source.document} · {source.dept}</span>
                            <p className="source-extrait">{source.extrait}</p>
                            {source.source_url && (
                              <a href={source.source_url} target="_blank" rel="noopener noreferrer" className="source-link">
                                Source officielle
                              </a>
                            )}
                          </li>
                        ))}
                      </ul>
                    )}
                  </>
                )}
              </div>
            </div>
            ))}
            {historyLoading && !historyOpen && <div className="typing">Chargement de la conversation…</div>}
            {sending && (
              <div className="typing" role="status" aria-live="polite">
                <span>Génération de la réponse en cours</span>
                <span className="typing-dots" aria-hidden="true"><i /><i /><i /></span>
                <span className="typing-elapsed">· {formatDuration(thinkingSeconds)}</span>
              </div>
            )}
          </div>
          {showScrollDown && (
            <button
              type="button"
              className="chat-scroll-down"
              onClick={scrollToLatestMessage}
              aria-label="Faire défiler jusqu'au dernier message"
              title="Aller au dernier message"
            >
              ↓
            </button>
          )}
        </div>
        <div className="suggestions">
          {[
            orientationQuestion,
            'Faire ma préinscription',
            'Demander un rendez-vous',
            'Où en est ma candidature ?',
            'Comparer prépa et licence',
          ].map(suggestion => (
            <button key={suggestion} disabled={sending || historyLoading} onClick={() => send(suggestion)}>
              <span>✦</span> {suggestion}
            </button>
          ))}
        </div>
        <form className="chat-input" onSubmit={event => { event.preventDefault(); send() }}>
          <span className="attach" aria-hidden="true">↗</span>
          <input dir="auto" value={input} onChange={e => setInput(e.target.value)} placeholder="Posez une question sur votre projet ou votre formation…" />
          <VoiceInput
            disabled={sending || historyLoading}
            onText={text => setInput(current => [current.trim(), text].filter(Boolean).join(' '))}
          />
          <button disabled={sending || historyLoading} aria-label="Envoyer">➤</button>
        </form>
      </div>
      </div>

      <aside className="assistant-aside">
        <div className="profile-side">
          <p className="eyebrow"><span>✓</span> Profil analysé par l'IA</p>
          {candidateProfile?.goals ? (
            <>
              <h3>Votre objectif professionnel</h3>
              <div className="assistant-goal-card">
                
                <p className="goal-text">« {candidateProfile.goals} »</p>
              </div>
              <button
                className="profile-complete"
                onClick={() => setView('orientation')}
              >
                Voir mon orientation <span>→</span>
              </button>
            </>
          ) : (
            <>
              <h3>Votre projet se précise.</h3>
              <p>Renseignez votre objectif professionnel dans votre profil pour que l'assistant formule des réponses ultra-ciblées.</p>
              <button className="profile-complete" onClick={() => setView('profile')}>
                Définir mon objectif <span>→</span>
              </button>
            </>
          )}
        </div>
        <div className="source-list">
          <strong><span>▣</span> Catalogues &amp; Critères officiels</strong>
          <button type="button" onClick={() => setView('programs')}>
            <span className="catalogue-icon">▤</span> Formations IIT publiées (Ingénierie &amp; Prépa) <b>›</b>
          </button>
          <button type="button" onClick={() => setView('programs')}>
            <span className="catalogue-icon">▤</span> Formations ISB publiées (Licences &amp; Finance) <b>›</b>
          </button>
        </div>
        <div className="assistant-campus">
          <img src="/iit3.jpg" alt="Campus IIT" />
          <span className="assistant-campus-tag">SmartCampus</span>
          <strong>Ton avenir<br /><em>commence ici</em></strong>
          <p>Construis ton parcours, atteins tes objectifs.</p>
          <button type="button" onClick={() => setView('programs')}>Découvrir SmartCampus →</button>
        </div>
      </aside>

      {pendingDeleteConversation && (
        <div
          className="confirm-modal-backdrop"
          onClick={cancelDeleteConversation}
          role="presentation"
        >
          <div
            className="confirm-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="delete-conversation-title"
            aria-describedby="delete-conversation-desc"
            onClick={event => event.stopPropagation()}
          >
            <span className="confirm-modal-icon" aria-hidden="true">
              <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M4 7h16M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2m3 0-1 13a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1L6 7m5 4v6m4-6v6" /></svg>
            </span>
            <h3 id="delete-conversation-title">Supprimer cette discussion&nbsp;?</h3>
            <p id="delete-conversation-desc">
              La conversation «&nbsp;{(() => { const t = conversationTitle(pendingDeleteConversation); return t.length > 58 ? `${t.slice(0, 58)}…` : t })()}&nbsp;»
              et tous ses messages seront définitivement supprimés. Cette action est irréversible.
            </p>
            {deleteError && <p className="confirm-modal-error" role="alert">{deleteError}</p>}
            <div className="confirm-modal-actions">
              <button
                type="button"
                className="button ghost"
                onClick={cancelDeleteConversation}
                disabled={deletingConversationId !== null}
                autoFocus
              >
                Annuler
              </button>
              <button
                type="button"
                className="button danger"
                onClick={confirmDeleteConversation}
                disabled={deletingConversationId !== null}
              >
                {deletingConversationId !== null ? 'Suppression…' : 'Supprimer'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
function Empty({ text }) { return <EmptyState message={text} /> }