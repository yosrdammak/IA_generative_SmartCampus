import { useEffect, useRef, useState } from 'react'
import { api } from '../../api'
import './voiceInput.css'

const MAX_SECONDS = 60
const supported = Boolean(window.MediaRecorder && navigator.mediaDevices?.getUserMedia)

function microphoneError(error) {
  if (error.name === 'NotAllowedError') return 'Autorisez le micro dans votre navigateur pour dicter.'
  if (error.name === 'NotFoundError') return 'Aucun micro détecté.'
  return error.message || 'Le micro est indisponible.'
}

/** Bouton micro : enregistre, transcrit, puis rend le texte à relire avant l'envoi. */
export default function VoiceInput({ onText, disabled }) {
  const [status, setStatus] = useState('idle') // idle | starting | recording | transcribing
  const [seconds, setSeconds] = useState(0)
  const [error, setError] = useState('')
  const recorder = useRef(null)
  const mounted = useRef(true)

  useEffect(() => {
    mounted.current = true
    return () => {
      // Quitter la page coupe le micro sans rien envoyer.
      mounted.current = false
      if (recorder.current?.state === 'recording') recorder.current.stop()
    }
  }, [])

  useEffect(() => {
    if (status !== 'recording') return undefined
    const started = Date.now()
    const timer = setInterval(() => {
      const elapsed = Math.floor((Date.now() - started) / 1000)
      setSeconds(elapsed)
      if (elapsed >= MAX_SECONDS && recorder.current?.state === 'recording') recorder.current.stop()
    }, 250)
    return () => clearInterval(timer)
  }, [status])

  async function transcribe(audio) {
    setStatus('transcribing')
    try {
      const result = await api.transcribe(audio)
      if (mounted.current) onText(result.text)
    } catch (err) {
      if (mounted.current) setError(err.message)
    } finally {
      if (mounted.current) setStatus('idle')
    }
  }

  async function start() {
    setError('')
    setSeconds(0)
    setStatus('starting')
    let stream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, noiseSuppression: true } })
      const release = () => stream.getTracks().forEach(track => track.stop())
      if (!mounted.current) return release()
      const chunks = []
      const current = new MediaRecorder(stream, { audioBitsPerSecond: 64000 })
      current.ondataavailable = event => event.data.size && chunks.push(event.data)
      current.onstop = () => {
        release()
        if (mounted.current) transcribe(new Blob(chunks, { type: current.mimeType }))
      }
      recorder.current = current
      current.start()
      setStatus('recording')
    } catch (err) {
      stream?.getTracks().forEach(track => track.stop())
      if (!mounted.current) return
      setError(microphoneError(err))
      setStatus('idle')
    }
  }

  if (!supported) return null
  const recording = status === 'recording'
  const label = recording ? 'Arrêter la dictée' : status === 'transcribing' ? 'Transcription en cours' : 'Dicter ma question'
  return (
    <span className="voice-input">
      <button
        type="button"
        className={`voice-button ${status}`}
        onClick={recording ? () => recorder.current?.stop() : start}
        disabled={!recording && (disabled || status !== 'idle')}
        aria-label={label}
        title={label}
      >
        {recording ? (
          <svg width="16" height="16" viewBox="0 0 18 18" fill="currentColor" aria-hidden="true"><rect x="4" y="4" width="10" height="10" rx="2" /></svg>
        ) : (
          <svg width="16" height="16" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><rect x="6.5" y="1.5" width="5" height="9" rx="2.5" /><path d="M3.5 8.5a5.5 5.5 0 0 0 11 0M9 14v2.5" /></svg>
        )}
      </button>
      {(status === 'recording' || status === 'transcribing' || error) && (
        <span className={`voice-status${error ? ' error' : ''}`} role={error ? 'alert' : 'status'}>
          {error || (recording ? `Enregistrement… ${seconds} s / ${MAX_SECONDS} s` : 'Transcription en cours…')}
        </span>
      )}
    </span>
  )
}
