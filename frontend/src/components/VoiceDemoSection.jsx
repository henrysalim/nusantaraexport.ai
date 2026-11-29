import { useState, useEffect, useRef } from 'react'
import { cleanForSpeech } from '../utils/speech'
import { Volume2, Square, ExternalLink, Zap, Loader } from 'lucide-react'
import { sendChatMessage } from '../services/api'
import AIConfidenceBadge from './AIConfidenceBadge'
import AIThinkingPanel from './AIThinkingPanel'
import AIFeedbackWidget from './AIFeedbackWidget'
import { SkeletonChat } from './SkeletonLoader'
import { useSubscription } from '../context/SubscriptionContext'
import { Link } from 'react-router-dom'

const EXAMPLES = [
  'Apa saja syarat ekspor kopi ke Jepang?',
  'Produk saya keripik singkong, negara mana yang cocok?',
  'Berapa biaya ekspor kerajinan kayu ke Eropa?',
  'Simulasikan dry run ekspor saya',
  'Bantu nego harga dengan buyer',
  'Kapan waktu terbaik ekspor kopi?',
]

const STATUS = {
  idle:       { label: 'Tekan tombol untuk bicara', color: 'bg-accent' },
  listening:  { label: 'Mendengarkan...', color: 'bg-red-600 animate-pulse' },
  processing: { label: 'Sedang mencari jawaban...', color: 'bg-secondary' },
  speaking:   { label: 'Jawaban ditemukan', color: 'bg-accent' },
  error:      { label: 'Gagal mendapat jawaban', color: 'bg-red-500' },
}

const renderClickableSources = (sourceText) => {
  if (!sourceText) return null
  const text = Array.isArray(sourceText) ? sourceText.join(' | ') : String(sourceText)
  const regex = /\[([^\]]+)\]\((https?:\/\/[^\)]+)\)/g
  const matches = []
  let match
  while ((match = regex.exec(text)) !== null) {
    matches.push({ title: match[1], url: match[2] })
  }

  if (matches.length === 0) {
    return (
      <div className="flex flex-wrap gap-2">
        <a
          href="https://insw.go.id"
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-accent/10 hover:bg-accent hover:text-white border border-accent/30 rounded-xl text-xs font-black text-accent transition-all duration-200 shadow-sm"
        >
          <span>Portal INSW</span>
          <ExternalLink size={13} />
        </a>
        <a
          href="https://kemendag.go.id"
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-accent/10 hover:bg-accent hover:text-white border border-accent/30 rounded-xl text-xs font-black text-accent transition-all duration-200 shadow-sm"
        >
          <span>Kementerian Perdagangan</span>
          <ExternalLink size={13} />
        </a>
        <a
          href="https://customs.go.id"
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-accent/10 hover:bg-accent hover:text-white border border-accent/30 rounded-xl text-xs font-black text-accent transition-all duration-200 shadow-sm"
        >
          <span>Bea Cukai RI</span>
          <ExternalLink size={13} />
        </a>
      </div>
    )
  }

  return matches.map((m, i) => (
    <a
      key={i}
      href={m.url}
      target="_blank"
      rel="noopener noreferrer"
      className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-accent/10 hover:bg-accent hover:text-white border border-accent/30 rounded-xl text-xs font-black text-accent transition-all duration-200 shadow-sm hover:shadow-md"
    >
      <span>{m.title}</span>
      <ExternalLink size={13} />
    </a>
  ))
}

const renderFormattedText = (text) => {
  if (!text) return null
  try {
    const lines = String(text).split('\n')
    return lines.map((line, idx) => {
      if (line.startsWith('### ')) {
        return (
          <h3 key={idx} className="text-base font-black text-secondary mt-5 mb-2 border-b border-slate-100 pb-1 flex items-center gap-2">
            {line.replace('### ', '')}
          </h3>
        )
      }
      if (line.startsWith('## ')) {
        return (
          <h2 key={idx} className="text-lg font-black text-secondary mt-6 mb-2 border-b border-slate-200 pb-1">
            {line.replace('## ', '')}
          </h2>
        )
      }

      const renderInline = (str) => {
        const parts = []
        let lastIndex = 0
        const combinedRegex = /\[([^\]]+)\]\((https?:\/\/[^\)]+)\)|\*\*([^*]+)\*\*/g
        let match

        while ((match = combinedRegex.exec(str)) !== null) {
          if (match.index > lastIndex) {
            parts.push(str.substring(lastIndex, match.index))
          }

          if (match[1] && match[2]) {
            parts.push(
              <a
                key={match.index}
                href={match[2]}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 font-black text-accent hover:text-accent-dark underline decoration-2 underline-offset-2 transition-colors mx-1 px-2 py-0.5 bg-accent/10 rounded-lg text-xs"
              >
                <span>{match[1]}</span>
                <ExternalLink size={11} className="inline" />
              </a>
            )
          } else if (match[3]) {
            parts.push(
              <strong key={match.index} className="font-black text-secondary">
                {match[3]}
              </strong>
            )
          }

          lastIndex = combinedRegex.lastIndex
        }

        if (lastIndex < str.length) {
          parts.push(str.substring(lastIndex))
        }

        return parts.length > 0 ? parts : str
      }

      if (line.trim() === '') {
        return <div key={idx} className="h-1.5" />
      }

      return (
        <p key={idx} className="my-1 leading-relaxed font-medium text-[15px] text-secondary">
          {renderInline(line)}
        </p>
      )
    })
  } catch (err) {
    console.error('renderFormattedText error:', err)
    return <div className="whitespace-pre-line">{String(text)}</div>
  }
}

/** Props: compact (bool) — tampilan tanpa kartu/padding besar untuk panel Asisten AI. */
export default function VoiceDemoSection({ compact = false }) {
  const { hasTokens, consumeTokens, tokensRemaining, tokenQuota, tier } = useSubscription()
  const [status, setStatus] = useState('idle')
  const [inputText, setInputText] = useState('')
  const [queryResult, setQueryResult] = useState(null)
  const [aiMetadata, setAiMetadata] = useState(null)
  const [isReadingAnswer, setIsReadingAnswer] = useState(false)
  const [detectedIntent, setDetectedIntent] = useState('')
  const [inferenceId, setInferenceId] = useState('')
  const [micError, setMicError] = useState('')
  const recognitionRef = useRef(null)

  useEffect(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
    if (SpeechRecognition) {
      recognitionRef.current = new SpeechRecognition()
      recognitionRef.current.continuous = false
      recognitionRef.current.interimResults = false
      recognitionRef.current.lang = 'id-ID'

      recognitionRef.current.onstart = () => {
        setMicError('')
        setStatus('listening')
      }
      recognitionRef.current.onend = () => {}
      recognitionRef.current.onresult = (event) => {
        const transcript = event.results[0][0].transcript
        setInputText(transcript)
        handleQuery(transcript)
      }
      recognitionRef.current.onerror = (event) => {
        console.error('Speech recognition error:', event.error)
        if (event.error === 'not-allowed') {
          setMicError('Izin mikrofon ditolak/diblokir. Harap izinkan mikrofon di pengaturan browser Anda (klik ikon gembok di sebelah URL).')
        } else if (event.error === 'no-speech') {
          setMicError('Suara tidak terdeteksi. Silakan bicara lebih dekat ke mikrofon dan coba lagi.')
        } else if (event.error === 'network') {
          setMicError('Server pengenalan suara browser (Google/Apple Speech Service) gagal terhubung. Ini sering terjadi karena pemblokiran DNS oleh provider internet tertentu (seperti IndiHome/Telkomsel) atau jika Anda menggunakan VPN. Silakan ketik langsung di kolom teks di bawah atau segarkan browser.')
        } else {
          setMicError(`Perekaman gagal (${event.error}). Silakan coba lagi.`)
        }
        setStatus('idle')
      }
    } else {
      setMicError('Browser Anda tidak mendukung input suara bawaan. Silakan gunakan Google Chrome, Safari, atau Microsoft Edge.')
    }
  }, [])

  const handleQuery = async (query) => {
    // Cek kuota token sebelum mengirim request
    if (!hasTokens) {
      setStatus('error')
      return
    }

    setStatus('processing')
    setQueryResult(null)
    setAiMetadata(null)
    setInferenceId('')

    try {
      const response = await sendChatMessage(query, {
        current_page: 'assistant',
        user_commodity: 'umum'
      })

      const data = response.data
      const reply = data.reply || ''

      // Hitung & kurangi token setelah response diterima
      consumeTokens(query, reply)

      setQueryResult({
        answer: reply,
        context_used: data.referenced_sources || '[Portal INSW](https://insw.go.id) | [Kementerian Perdagangan](https://kemendag.go.id) | [Bea Cukai RI](https://customs.go.id)'
      })
      setDetectedIntent(data.detected_intent || '')
      setAiMetadata(data.ai_metadata || null)
      setInferenceId(data.inference_id || data.ai_metadata?.inference_id || (window.crypto?.randomUUID ? window.crypto.randomUUID() : '11111111-1111-1111-1111-111111111111'))
      setStatus('speaking')
    } catch (error) {
      console.error('Chatbot API error:', error)
      setQueryResult({
        answer: 'Maaf, server AI sedang tidak dapat dihubungi. Pastikan backend berjalan di port 8081 dan coba lagi.',
        context_used: []
      })
      setDetectedIntent('error')
      setAiMetadata(null)
      setInferenceId('')
      setStatus('error')
    }
  }

  const handleMic = () => {
    if (!recognitionRef.current) {
      setMicError('Browser Anda tidak mendukung input suara. Mengalihkan ke pertanyaan contoh secara otomatis...')
      setInputText('Apa saja syarat ekspor kopi ke Jepang?')
      handleQuery('Apa saja syarat ekspor kopi ke Jepang?')
      return
    }
    setMicError('')
    if (status === 'idle' || status === 'speaking') {
      try {
        recognitionRef.current.start()
        setStatus('listening')
      } catch (err) {
        setMicError('Mikrofon sedang digunakan atau tidak diizinkan browser.')
      }
    } else {
      setMicError('Browser Anda tidak mendukung fitur Suara. Silakan gunakan kolom teks di bawah.')
    }
  }

  const handleTextSubmit = () => {
    if (!inputText.trim() || status === 'processing') return
    handleQuery(inputText)
  }

  const toggleReadAnswer = () => {
    if (isReadingAnswer) {
      window.speechSynthesis.cancel()
      setIsReadingAnswer(false)
      return
    }
    if (!queryResult?.answer) return
    const utterance = new SpeechSynthesisUtterance(cleanForSpeech(queryResult.answer))
    utterance.lang = 'id-ID'
    utterance.rate = 0.95
    utterance.onend = () => setIsReadingAnswer(false)
    utterance.onerror = () => setIsReadingAnswer(false)
    window.speechSynthesis.speak(utterance)
    setIsReadingAnswer(true)
  }

  return (
    <div className={compact ? '' : 'bg-white danantara-card rounded-[2.5rem] p-10 md:p-12'} role="region" aria-label="Konsultasi ekspor lewat suara atau teks">
      <div className={compact ? 'text-center' : 'max-w-xl mx-auto text-center'}>
        <h2 className={`${compact ? 'text-xl' : 'text-3xl'} font-display font-black text-secondary mb-4`}>Konsultasi Ekspor</h2>
        <p className="text-secondary/50 font-medium mb-6">
          Tanya apa saja seputar regulasi, biaya, dan peluang ekspor. Bisa lewat suara atau ketik.
        </p>

        {/* Banner kuota token habis */}
        {!hasTokens && tier !== 'premium' && (
          <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-2xl flex items-center justify-between gap-3 animate-fadeInUp">
            <div className="flex items-center gap-2.5 text-left">
              <div className="w-8 h-8 bg-red-100 rounded-xl flex items-center justify-center shrink-0">
                <Zap size={15} className="text-red-500" />
              </div>
              <div>
                <p className="text-sm font-black text-red-700">Kuota token harian habis</p>
                <p className="text-xs text-red-500 font-medium">Reset otomatis tengah malam. Upgrade untuk lebih banyak token.</p>
              </div>
            </div>
            <Link
              to="/langganan"
              id="btn-chatbot-token-exhausted-upgrade"
              className="shrink-0 px-3 py-1.5 bg-red-500 text-white text-xs font-black rounded-xl hover:bg-red-600 transition-colors"
            >
              Upgrade →
            </Link>
          </div>
        )}

        {/* Token usage mini-indicator (Free & Starter) */}
        {tier !== 'premium' && tokenQuota !== Infinity && tokensRemaining > 0 && (
          <div className="mb-6 flex items-center justify-center gap-2 text-xs text-secondary/40 font-medium">
            <div className="w-20 h-1.5 bg-slate-100 rounded-full overflow-hidden">
              <div
                className={`h-full rounded-full transition-all ${
                  (tokensRemaining / tokenQuota) < 0.2 ? 'bg-red-400' :
                  (tokensRemaining / tokenQuota) < 0.5 ? 'bg-amber-400' : 'bg-green-400'
                }`}
                style={{ width: `${Math.min(100, (tokensRemaining / tokenQuota) * 100)}%` }}
              />
            </div>
            <span>{tokensRemaining.toLocaleString('id-ID')} token tersisa</span>
          </div>
        )}

        {/* Big Mic Button */}
        <div className="flex flex-col items-center gap-6 mb-10">
          <button
            onClick={handleMic}
            disabled={status === 'processing'}
            className={`w-28 h-28 rounded-full flex items-center justify-center text-white shadow-2xl transition-all hover:scale-105 active:scale-95 ${STATUS[status].color}`}
            aria-label={status === 'listening' ? 'Tekan untuk berhenti' : 'Tekan untuk mulai berbicara'}
          >
            {status === 'listening' ? (
              <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect width="14" height="14" x="5" y="5" rx="2" /></svg>
            ) : status === 'processing' ? (
              <svg className="animate-spin" xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M21 12a9 9 0 1 1-6.219-8.56" /></svg>
            ) : (
              <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><rect width="6" height="10" x="9" y="2" rx="3" /><path d="M5 10a7 7 0 0 0 14 0" /><line x1="12" x2="12" y1="17" y2="22" /></svg>
            )}
          </button>
          <div className="px-6 py-2 bg-slate-soft rounded-full border border-slate-200" role="status" aria-live="polite">
            <span className="text-sm font-black text-secondary uppercase tracking-widest">{STATUS[status].label}</span>
          </div>
          {micError && (
            <div className="max-w-md mx-auto p-4 bg-red-50 border border-red-100 text-red-600 text-xs font-bold rounded-2xl animate-fadeIn text-center">
              ⚠️ {micError}
            </div>
          )}
        </div>

        {/* Text Input */}
        <div className="flex flex-col sm:flex-row gap-3 mb-6">
          <label htmlFor="voice-input" className="sr-only">Ketik pertanyaan ekspor Anda</label>
          <input
            id="voice-input"
            className="flex-1 px-5 py-4 bg-slate-soft border border-slate-200 rounded-2xl font-bold text-secondary outline-none focus:border-accent focus:ring-2 focus:ring-accent/20 transition-colors min-w-0"
            type="text"
            placeholder="Atau ketik pertanyaan Anda di sini..."
            value={inputText}
            onChange={e => setInputText(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && handleTextSubmit()}
          />
          <button onClick={handleTextSubmit} disabled={status === 'processing'} className="btn-primary px-8 py-4 justify-center whitespace-nowrap" aria-label="Kirim pertanyaan">
            {status === 'processing' && <Loader size={18} className="animate-spin" aria-hidden="true" />} Kirim
          </button>
        </div>

        {/* Example Pills */}
        <div className="flex flex-wrap gap-2 justify-center mb-8" role="group" aria-label="Contoh pertanyaan">
          {EXAMPLES.map((ex, i) => (
            <button key={i}
              className="px-3 py-1.5 bg-accent-light border border-accent/10 rounded-full text-xs text-accent font-bold hover:bg-accent hover:text-white transition-all disabled:opacity-60 disabled:hover:bg-accent-light disabled:hover:text-accent"
              disabled={status === 'processing'}
              onClick={() => { setInputText(ex); handleQuery(ex) }}
            >
              {ex}
            </button>
          ))}
        </div>

        {/* Transcript */}
        {inputText && status !== 'idle' && (
          <div className="mb-8 p-6 bg-slate-soft rounded-2xl border border-dashed border-slate-300 text-left">
            <p className="text-secondary/60 text-xs font-bold uppercase tracking-wider mb-2">Pertanyaan Anda:</p>
            <p className="text-lg font-bold text-secondary italic">&ldquo;{inputText}&rdquo;</p>
          </div>
        )}

        {/* Processing Skeleton */}
        {status === 'processing' && (
          <div className="animate-fadeInUp">
            <SkeletonChat />
          </div>
        )}

        {/* Results */}
        {status === 'speaking' && queryResult && (
          <div className="bg-white border border-slate-200 rounded-3xl p-8 text-left animate-fadeInUp shadow-lg" role="region" aria-label="Jawaban AI" aria-live="polite">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <h4 className="text-secondary font-black text-xs uppercase tracking-[0.2em]">Jawaban NusantaraExport.AI</h4>
                {detectedIntent && detectedIntent !== 'fallback' && (
                  <span className="px-2 py-0.5 bg-accent-light text-accent text-[9px] font-black rounded-lg uppercase">
                    {detectedIntent.replace('_', ' ')}
                  </span>
                )}
              </div>
              <button
                onClick={toggleReadAnswer}
                className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-bold transition-all ${
                  isReadingAnswer
                    ? 'bg-accent text-white animate-pulse'
                    : 'bg-white border border-accent/20 text-accent hover:bg-accent hover:text-white'
                }`}
                aria-label={isReadingAnswer ? 'Hentikan pembacaan' : 'Dengarkan jawaban ini'}
                aria-pressed={isReadingAnswer}
              >
                {isReadingAnswer ? <Square size={14} fill="currentColor" /> : <Volume2 size={14} />}
                {isReadingAnswer ? 'Hentikan' : 'Dengarkan'}
              </button>
            </div>

            {/* AI Thinking Panel */}
            {aiMetadata?.thinking_steps?.length > 0 && (
              <div className="mb-4">
                <AIThinkingPanel steps={aiMetadata.thinking_steps} />
              </div>
            )}

            <div className="text-secondary leading-relaxed font-medium text-[15px] mb-6">
              {renderFormattedText(queryResult.answer)}
            </div>

            {/* Sources */}
            {queryResult.context_used && (
              <div className="pt-4 border-t border-accent/10 mb-4">
                <p className="text-[10px] font-black text-accent/70 uppercase tracking-widest mb-3">
                  {aiMetadata?.data_sources?.some(d => String(d).toLowerCase().includes('google') || String(d).toLowerCase().includes('search'))
                    ? '🌐 Sumber Rujukan Live Web (Gemini Search Grounding):'
                    : 'Sumber Rujukan Resmi:'}
                </p>
                <div className="flex flex-wrap gap-2">
                  {renderClickableSources(queryResult.context_used)}
                </div>
              </div>
            )}

            {/* AI Confidence Badge & Feedback Reaction Widget */}
            <div className="pt-4 border-t border-slate-100">
              {aiMetadata && (
                <AIConfidenceBadge
                  tier={aiMetadata.ai_tier}
                  confidence={aiMetadata.confidence}
                  modelUsed={aiMetadata.model_used}
                  responseTimeMs={aiMetadata.response_time_ms}
                  inferenceId={inferenceId || aiMetadata.inference_id}
                />
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
