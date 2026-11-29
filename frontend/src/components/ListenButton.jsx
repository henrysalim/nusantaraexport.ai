import { useEffect, useState } from 'react'
import { Volume2, Square } from 'lucide-react'
import { speak, stopSpeaking, speechSupported } from '../utils/speech'

/**
 * ListenButton — tombol "Dengarkan" (TTS browser, Bahasa Indonesia).
 *
 * Props:
 *   text  : string — teks/markdown yang akan dibacakan (dibersihkan otomatis, maks 1000 karakter)
 *   label : string — label tombol (default "Dengarkan")
 */
export default function ListenButton({ text, label = 'Dengarkan' }) {
  const [playing, setPlaying] = useState(false)
  useEffect(() => () => stopSpeaking(), [])
  if (!speechSupported() || !text) return null

  const toggle = () => {
    if (playing) { stopSpeaking(); setPlaying(false); return }
    if (speak(text, { onEnd: () => setPlaying(false) })) setPlaying(true)
  }
  return (
    <button type="button" onClick={toggle} aria-pressed={playing}
      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-slate-200 text-xs font-bold text-secondary hover:border-accent">
      {playing ? <Square size={12} /> : <Volume2 size={14} />} {playing ? 'Berhenti' : label}
    </button>
  )
}
