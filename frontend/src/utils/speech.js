// Utilitas suara (TTS) memakai speechSynthesis browser — gratis, tanpa server.

export const MAX_SPEECH_CHARS = 1000

/**
 * Ubah markdown/teks AI menjadi teks bacaan yang bersih:
 * buang URL, blok kode, tag <thinking>, simbol markdown, emoji dekoratif; batasi panjang.
 */
export function cleanForSpeech(text, maxChars = MAX_SPEECH_CHARS) {
  if (!text) return ''
  let t = String(text)
    .replace(/<thinking>[\s\S]*?<\/thinking>/gi, ' ')
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/\[([^\]]+)\]\((?:https?:\/\/|www\.)[^)]+\)/g, '$1')   // [teks](url) → teks
    .replace(/(?:https?:\/\/|www\.)\S+/g, ' ')                       // URL telanjang
    .replace(/^\s{0,3}#{1,6}\s*/gm, '')                              // heading
    .replace(/^\s*>\s?/gm, '')                                       // blockquote
    .replace(/^\s*[-*•]\s+/gm, '')                                   // bullet
    .replace(/(\*\*|__|\*|_|`|~~)/g, '')                             // tebal/miring/kode
    .replace(/\|/g, ', ')
    .replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]|\u{FE0F}/gu, '')   // emoji
    .replace(/\s*\n+\s*/g, '. ')
    .replace(/\s{2,}/g, ' ')
    .replace(/(\.\s*){2,}/g, '. ')
    .trim()
  if (t.length > maxChars) {
    const cut = t.slice(0, maxChars)
    const lastStop = cut.lastIndexOf('. ')
    t = (lastStop > maxChars * 0.6 ? cut.slice(0, lastStop + 1) : cut) + ' …'
  }
  return t
}

export const speechSupported = () => typeof window !== 'undefined' && 'speechSynthesis' in window

function pickIndonesianVoice() {
  const voices = window.speechSynthesis.getVoices() || []
  return voices.find((v) => v.lang === 'id-ID') || voices.find((v) => v.lang?.toLowerCase().startsWith('id')) || null
}

/** Bacakan teks (sudah dibersihkan). onEnd dipanggil saat selesai/berhenti. */
export function speak(text, { onEnd } = {}) {
  if (!speechSupported()) return false
  window.speechSynthesis.cancel()
  const u = new SpeechSynthesisUtterance(cleanForSpeech(text))
  u.lang = 'id-ID'
  const voice = pickIndonesianVoice()
  if (voice) u.voice = voice
  u.rate = 0.95
  u.onend = () => onEnd?.()
  u.onerror = () => onEnd?.()
  window.speechSynthesis.speak(u)
  return true
}

export function stopSpeaking() {
  if (speechSupported()) window.speechSynthesis.cancel()
}
