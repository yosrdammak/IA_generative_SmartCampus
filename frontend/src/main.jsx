import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import SmartCampus from './SmartCampus.jsx'
import './styles/professional.css'
import './styles/dashboard.css'
import './styles/sober.css'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <SmartCampus />
  </StrictMode>,
)
