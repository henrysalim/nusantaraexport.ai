import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { Sparkles, X, ClipboardList, MessageCircle } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useAssistant } from '../context/AssistantContext'
import ExportAgentPanel from './ExportAgentPanel'
import VoiceDemoSection from './VoiceDemoSection'

const MODES = [
  { key: 'rencana', label: 'Rencana Ekspor', hint: 'AI menyusun langkah', icon: <ClipboardList size={16} className="shrink-0" /> },
  { key: 'tanya', label: 'Tanya Cepat', hint: 'Regulasi, biaya, peluang', icon: <MessageCircle size={16} className="shrink-0" /> },
]

/**
 * FloatingAssistant — SATU tombol mengambang "Asisten AI" yang membuka panel samping berisi dua mode:
 *   • Rencana Ekspor (Export Agent, bekerja untuk produk aktif)
 *   • Tanya Cepat (Konsultasi AI, teks/suara)
 * Menggantikan dua tab terpisah di Dashboard. Hanya tampil untuk pengguna yang sudah login. Tanpa props.
 */
export default function FloatingAssistant() {
  const { isAuthenticated, user } = useAuth()
  const { open, mode, setMode, openAssistant, closeAssistant } = useAssistant()
  // Panel baru dipasang saat pertama dibuka, lalu dipertahankan agar proses agen tidak hilang saat panel ditutup.
  const [mounted, setMounted] = useState(false)
  if (open && !mounted) setMounted(true)

  useEffect(() => {
    if (!open) return
    const onKey = (e) => { if (e.key === 'Escape') closeAssistant() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, closeAssistant])

  if (!isAuthenticated) return null
  const modes = user?.role === 'buyer' ? MODES.filter((m) => m.key === 'tanya') : MODES
  const active = modes.some((m) => m.key === mode) ? mode : modes[0].key

  return (
    <>
      {!open && (
        <button type="button" onClick={() => openAssistant()} aria-label="Buka Asisten AI"
          className="pointer-events-auto flex items-center gap-2 bg-accent hover:opacity-90 text-white px-4 py-3 sm:px-5 rounded-full shadow-xl shadow-accent/30 font-black text-sm transition-transform hover:scale-105">
          <Sparkles size={18} /> <span>Asisten AI</span>
        </button>
      )}

      {mounted && createPortal(
        <>
          <div onClick={closeAssistant} aria-hidden="true"
            className={`fixed inset-0 z-[60] bg-black/40 transition-opacity ${open ? 'opacity-100' : 'opacity-0 pointer-events-none'}`} />
          <aside role="dialog" aria-modal="true" aria-label="Asisten AI" aria-hidden={!open} inert={!open}
            className={`pointer-events-auto fixed top-0 right-0 z-[61] h-full w-full sm:w-[480px] bg-white shadow-2xl flex flex-col transition-transform duration-300 ${open ? 'translate-x-0' : 'translate-x-full'}`}>
            <header className="flex items-center justify-between gap-3 px-5 py-4 border-b border-slate-200">
              <div className="flex items-center gap-2">
                <span className="w-9 h-9 rounded-xl bg-accent text-white flex items-center justify-center"><Sparkles size={18} /></span>
                <div>
                  <p className="font-black text-secondary leading-tight">Asisten AI</p>
                  <p className="text-[11px] text-secondary/50 font-medium">Alat bantu; verifikasi ke sumber resmi sebelum bertindak.</p>
                </div>
              </div>
              <button type="button" onClick={closeAssistant} aria-label="Tutup Asisten AI"
                className="w-9 h-9 rounded-xl hover:bg-slate-100 flex items-center justify-center text-secondary"><X size={18} /></button>
            </header>

            {modes.length > 1 && (
              <div role="tablist" aria-label="Mode asisten" className="grid grid-cols-2 gap-2 p-3 border-b border-slate-100 bg-slate-soft">
                {modes.map(({ key, label, hint, icon }) => (
                  <button key={key} type="button" role="tab" aria-selected={active === key} onClick={() => setMode(key)}
                    className={`flex items-center gap-2 px-3 py-2.5 rounded-xl text-left transition-colors ${active === key ? 'bg-secondary text-white shadow' : 'bg-white text-secondary border border-slate-200 hover:border-slate-300'}`}>
                    {icon}
                    <span><span className="block text-sm font-black leading-tight">{label}</span>
                      <span className={`block text-[10px] font-medium ${active === key ? 'text-white/70' : 'text-secondary/50'}`}>{hint}</span></span>
                  </button>
                ))}
              </div>
            )}

            <div className="flex-1 overflow-y-auto p-5">
              <div className={active === 'rencana' ? '' : 'hidden'}><ExportAgentPanel /></div>
              <div className={active === 'tanya' ? '' : 'hidden'}><VoiceDemoSection compact /></div>
            </div>
          </aside>
        </>,
        document.body
      )}
    </>
  )
}
